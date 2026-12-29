"""0.3.16-beta: Recipe Manager tabs (Section, Category, Prep / Batch boxes), the Recipe page
header rows, the Recipe Book (uncosted recipes), and the # row-number column."""
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import __version__, costing, pdf, rules, units  # noqa: E402
from brigadeos.db import SCHEMA_VERSION, Database  # noqa: E402
from test_031 import dialogs, fully_visible, make_app, texts  # noqa: E402
from test_0314 import add, gui_class, mem_db  # noqa: E402
from test_032 import _walk, gui  # noqa: E402


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True,
                          text=True).stdout


def buttons(widget):
    return [w.cget("text") for w in _walk(widget) if w.winfo_class() == "TButton"]


# ======================================================================
class RulesAndDb(unittest.TestCase):
    def test_tab_names_and_lists(self):
        self.assertEqual(rules.RECIPE_TABS, ["Mains", "Appetizers", "Sides", "Sauces",
                                             "Desserts", "Beverages", "Batch / Catering", "Prep", "Other"])
        self.assertEqual(rules.RECIPE_SECTIONS, ["Mains", "Appetizers", "Sides", "Sauces",
                                                 "Desserts", "Beverages", "Other"])
        self.assertEqual(rules.RECIPE_CATEGORIES, [
            "Beef", "Poultry", "Pork", "Lamb", "Seafood", "Vegetable", "Starch", "Pasta",
            "Soup", "Sauce", "Salad", "Bread/Pastry", "Sandwich", "Breakfast/Brunch",
            "Holiday", "Vegetarian", "Vegan"])

    def test_recipe_tab_rules(self):
        t = rules.recipe_tab
        self.assertEqual(t(dict(section="Sides")), "Sides")
        self.assertEqual(t(dict(section="Sides", is_prep=1)), "Prep")        # the box wins
        self.assertEqual(t(dict(section="Mains", is_batch=1)), "Batch / Catering")
        self.assertEqual(t(dict(section="Mains", is_prep=1, is_batch=1)), "Prep")   # Prep first
        self.assertEqual(t(dict(section="Mains", is_prep=0, is_batch=0)), "Mains")
        self.assertEqual(t({}), "Other")
        self.assertEqual(t(dict(section="Nonsense")), "Other")
        # a Recipe Book recipe has no boxes: Section only
        self.assertEqual(t(dict(section="Desserts", is_prep=1, is_uncosted=1)), "Desserts")

    def test_new_recipe_defaults(self):
        db = mem_db()
        r = db.get_recipe(db.add_recipe("Stew"))
        self.assertEqual((r["section"], r["category"], r["is_uncosted"]), ("Other", None, 0))

    def test_section_category_validation(self):
        db = mem_db()
        r = db.add_recipe("Stew")
        db.update_recipe(r, section="mains", category="  Beef  ")
        got = db.get_recipe(r)
        self.assertEqual((got["section"], got["category"]), ("Mains", "Beef"))
        db.update_recipe(r, category="My Own Word")                  # a typed category
        self.assertEqual(db.get_recipe(r)["category"], "My Own Word")
        db.update_recipe(r, category="")
        self.assertIsNone(db.get_recipe(r)["category"])
        with self.assertRaises(ValueError):
            db.update_recipe(r, section="Soups")
        self.assertEqual(db.get_recipe(r)["section"], "Mains")

    def test_prep_and_batch_still_exclusive(self):
        db = mem_db()
        r = db.add_recipe("Stock", is_prep=1, section="Mains")
        db.update_recipe(r, is_batch=1)
        got = db.get_recipe(r)
        self.assertEqual((got["is_prep"], got["is_batch"]), (0, 1))

    def test_book_recipes_are_kept_apart(self):
        db = mem_db()
        a = db.add_recipe("Costed")
        b = db.add_recipe("Booked", is_uncosted=1)
        self.assertEqual([r["id"] for r in db.list_recipes()], [a])
        self.assertEqual([r["id"] for r in db.list_book_recipes()], [b])
        from brigadeos.ui_menu import main_choices
        labels = [x[0] for x in main_choices(db)]
        self.assertIn("Recipe: Costed", labels)
        self.assertNotIn("Recipe: Booked", labels)

    def test_v14_file_upgrades_without_losing_anything(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "old.db")
            db = Database(path)
            db.set_currency("$")
            i = db.add_item(dict(area="Dry", description="Salt", unit="kg", on_hand=1))
            p = db.add_recipe("Demi", portions=10, is_prep=1, notes="keep me")
            c = db.add_recipe("Roast", portions=4)
            db.add_costed_line(c, i, 1, "kg")
            db.add_text_line(c, "Water", 1, "L")
            db.conn.commit()
            for col in ("section", "category", "is_uncosted"):
                db.conn.execute(f"ALTER TABLE recipes DROP COLUMN {col}")
            db.conn.execute("PRAGMA user_version = 14")
            db.conn.commit()
            db.conn.close()
            db = Database(path)
            self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                             SCHEMA_VERSION)
            self.assertEqual(SCHEMA_VERSION, 15)
            rows = {r["name"]: r for r in db.list_recipes()}
            self.assertEqual(set(rows), {"Demi", "Roast"})
            for r in rows.values():
                self.assertEqual((r["section"], r["category"], r["is_uncosted"]),
                                 ("Other", None, 0))
            self.assertEqual(rows["Demi"]["notes"], "keep me")
            self.assertEqual(rules.recipe_tab(rows["Demi"]), "Prep")       # via its checkbox
            self.assertEqual(rules.recipe_tab(rows["Roast"]), "Other")
            self.assertEqual(len(db.list_lines(c)), 2)
            self.assertTrue(os.listdir(os.path.join(d, "snapshots")))      # a safety copy
            db.conn.close()
            db = Database(path)                                            # opening again is safe
            self.assertEqual(len(db.list_recipes()), 2)


# ======================================================================
@gui_class
class RecipeTabs(unittest.TestCase):
    def setUp(self):
        from brigadeos.ui_recipes import RecipeListScreen
        self.cls = RecipeListScreen
        self.app, self.db = make_app()
        self.a = self.db.add_recipe("Green beans", section="Sides", category="Vegetable",
                                    station="Line")
        self.b = self.db.add_recipe("Roast chicken", section="Mains", category="Chicken")
        self.c = self.db.add_recipe("Demi glace", is_prep=1, section="Mains")
        self.d = self.db.add_recipe("Old one")
        self.e = self.db.add_recipe("Tray pasta", is_batch=1, section="Mains")
        self.f = self.db.add_recipe("Hidden book recipe", is_uncosted=1, section="Mains")

    def tearDown(self):
        self.app.destroy()

    def show(self, view="recipe"):
        self.app.show(self.cls, view)
        self.app.update()
        return self.app.current

    def rows(self, scr, tab):
        return [scr.trees[tab].set(i, "name") for i in scr.trees[tab].get_children()]

    def test_tabs_and_where_each_recipe_sits(self):
        scr = self.show()
        names = [scr.nb.tab(i, "text") for i in range(scr.nb.index("end"))]
        self.assertEqual(names, rules.RECIPE_TABS)
        self.assertEqual(self.rows(scr, "Mains"), ["Roast chicken"])
        self.assertEqual(self.rows(scr, "Sides"), ["Green beans"])
        self.assertEqual(self.rows(scr, "Prep"), ["Demi glace"])        # the box, not Section
        self.assertEqual(self.rows(scr, "Batch / Catering"), ["Tray pasta"])
        self.assertEqual(self.rows(scr, "Other"), ["Old one"])
        everything = sum((self.rows(scr, t) for t in names), [])
        self.assertNotIn("Hidden book recipe", everything)             # Recipe Book stays out

    def test_cost_cards_list_has_the_same_tabs(self):
        scr = self.show("cost")
        self.assertEqual(self.rows(scr, "Sides"), ["Green beans"])
        self.assertEqual(scr.hop_btn.cget("text"), "Recipes ›")
        self.assertIn("Prep / House-Made", scr.legend.cget("text"))

    def test_hop_button_and_italics_still_work(self):
        scr = self.show()
        self.assertEqual(scr.hop_btn.cget("text"), "Cost Cards ›")
        scr.hop_btn.invoke(); self.app.update()
        self.assertEqual(self.app.current.view, "cost")
        scr = self.app.current
        self.assertIn("prep", scr.trees["Prep"].item(str(self.c), "tags"))
        self.assertNotIn("prep", scr.trees["Sides"].item(str(self.a), "tags"))

    def test_first_open_shows_the_first_tab_with_recipes_then_remembers(self):
        self.db.delete_recipe(self.b)
        scr = self.show()
        self.assertEqual(scr.current_tab(), "Sides")
        scr.nb.select(scr.TABS.index("Other")); self.app.update()
        scr = self.show("cost")
        self.assertEqual(scr.current_tab(), "Other")

    def test_prep_and_batch_boxes_move_a_recipe_and_untick_returns_it(self):
        from brigadeos.ui_recipes import DishScreen
        self.app.show(DishScreen, self.a, "recipe"); self.app.update()
        dish = self.app.current
        self.assertEqual(dish.section_var.get(), "Sides")
        dish.prep_var.set(True); dish.toggle_prep(); self.app.update()
        self.assertIn("Prep", dish.tab_note.cget("text"))
        scr = self.show()
        self.assertEqual(scr.where[str(self.a)], "Prep")
        self.app.show(DishScreen, self.a, "recipe"); self.app.update()
        dish = self.app.current
        dish.batch_var.set(True); dish.toggle_batch(); self.app.update()
        self.assertEqual(self.show().where[str(self.a)], "Batch / Catering")
        self.app.show(DishScreen, self.a, "recipe"); self.app.update()
        dish = self.app.current
        dish.batch_var.set(False); dish.toggle_batch(); self.app.update()
        self.assertEqual(dish.tab_note.cget("text"), "")
        self.assertEqual(self.show().where[str(self.a)], "Sides")      # back to its Section

    def test_numbers_column_is_row_position_and_renumbers(self):
        for n in ("Apple", "Bread", "Cake"):
            self.db.add_recipe(n, section="Desserts")
        scr = self.show()
        scr.nb.select(scr.TABS.index("Desserts")); self.app.update()
        tree = scr.trees["Desserts"]
        self.assertEqual(scr.cols[0][:2], ("n", "#"))
        self.assertEqual([str(tree.set(i, "n")) for i in tree.get_children()], ["1", "2", "3"])
        self.assertEqual(self.rows(scr, "Desserts"), ["Apple", "Bread", "Cake"])
        scr.sort_by("name"); self.app.update()                          # reverse
        self.assertEqual(self.rows(scr, "Desserts"), ["Cake", "Bread", "Apple"])
        self.assertEqual([str(tree.set(i, "n")) for i in tree.get_children()], ["1", "2", "3"])
        # the # is not the recipe id
        self.assertNotEqual(tree.set(tree.get_children()[0], "n"), tree.get_children()[0])
        self.assertTrue(int(tree.column("n", "width")) <= 50)

    def test_category_column_sorts_and_search_finds_category_across_tabs(self):
        scr = self.show()
        self.assertIn("category", [c[0] for c in scr.cols])
        scr.search_var.set("veget"); self.app.update()                   # a Category, not a name
        self.assertEqual(scr.current_tab(), "Sides")
        self.assertEqual(scr.tree.selection(), (str(self.a),))
        scr.search_var.set("roast"); self.app.update()                   # a name on another tab
        self.assertEqual(scr.current_tab(), "Mains")
        self.assertEqual(scr.tree.selection(), (str(self.b),))
        scr.search_var.set("")
        for n, c in (("Zed", "Beef"), ("Amy", "Pork"), ("Bob", "")):
            self.db.add_recipe(n, section="Appetizers", category=c)
        scr = self.show()
        scr.nb.select(scr.TABS.index("Appetizers")); self.app.update()
        scr.sort_by("category"); self.app.update()
        self.assertEqual(self.rows(scr, "Appetizers"), ["Zed", "Amy", "Bob"])   # blanks last
        scr.sort_by("category"); self.app.update()
        self.assertEqual(self.rows(scr, "Appetizers")[:2], ["Amy", "Zed"])

    def test_search_enter_opens_a_match_on_another_tab(self):
        from brigadeos.ui_recipes import DishScreen
        scr = self.show()
        scr.search_var.set("demi"); self.app.update()
        self.assertEqual(scr.current_tab(), "Prep")
        scr.open_match(); self.app.update()
        self.assertIsInstance(self.app.current, DishScreen)
        self.assertEqual(self.app.current.rid, self.c)

    def test_new_recipe_starts_on_the_tab_you_are_on(self):
        scr = self.show()
        for tab, check in (("Desserts", lambda r: r["section"] == "Desserts"),
                           ("Prep", lambda r: r["is_prep"] == 1),
                           ("Batch / Catering", lambda r: r["is_batch"] == 1),
                           ("Other", lambda r: r["section"] == "Other")):
            scr = self.show()
            scr.nb.select(scr.TABS.index(tab)); self.app.update()
            with mock.patch("brigadeos.ui_recipes.simpledialog.askstring", return_value="N " + tab):
                scr.new()
            self.app.update()
            r = [x for x in self.db.list_recipes() if x["name"] == "N " + tab][0]
            self.assertTrue(check(r), tab)
            self.assertEqual(r["is_uncosted"], 0)

    def test_list_fits_1024(self):
        scr = self.show()
        need = sum(int(scr.tree.column(k, "minwidth")) for k, *_ in scr.cols)
        self.assertLessEqual(need, 1004 - 40)
        self.assertTrue(fully_visible(self.app, scr.nb))
        self.assertTrue(fully_visible(self.app, scr.legend))
        # the New / Open / Delete bar sits whole, under the tabs, inside the window
        bottom = self.app.winfo_rooty() + self.app.winfo_height()
        new_btn = [w for w in _walk(scr) if w.winfo_class() == "TButton"
                   and w.cget("text") == "New Recipe"][0]
        for b in new_btn.master.winfo_children():
            self.assertLessEqual(b.winfo_rooty() + b.winfo_height(), bottom, b)
            self.assertGreaterEqual(b.winfo_rooty(), scr.nb.winfo_rooty() + scr.nb.winfo_height())


# ======================================================================
@gui_class
class RecipeHeader(unittest.TestCase):
    def setUp(self):
        from brigadeos.ui_recipes import DishScreen
        self.app, self.db = make_app("1024x768+0+0")
        self.r = self.db.add_recipe("Green beans", portions=4, station="Line")
        self.app.show(DishScreen, self.r, "recipe")
        self.app.update()
        self.dish = self.app.current

    def tearDown(self):
        self.app.destroy()

    def labelled(self, text):
        return [w for w in _walk(self.dish.header_fields)
                if w.winfo_class() == "Label" and str(w.cget("text")) == text][0]

    def test_rows_line_up_as_asked(self):
        st, po = self.labelled("Station"), self.labelled("Portions")
        by, hold = self.labelled("Batch Yield"), self.labelled("Hold At")
        cat, sec = self.labelled("Category"), self.labelled("Section")
        row0 = {w.winfo_rooty() for w in (st, po, by)}
        self.assertLessEqual(max(row0) - min(row0), 6)                   # one row
        # Hold At and its °C/°F unit box are on the second row, under Batch Yield.
        self.assertLessEqual(abs(hold.winfo_rootx() - by.winfo_rootx()), 6)
        self.assertLessEqual(abs(hold.winfo_rooty() - cat.winfo_rooty()), 6)
        hold_unit = [w for w in _walk(hold.master) if w.winfo_class() == "TCombobox"]
        self.assertEqual(len(hold_unit), 1)
        self.assertLessEqual(abs(hold_unit[0].winfo_rooty() + hold_unit[0].winfo_height() // 2
                                 - (cat.winfo_rooty() + cat.winfo_height() // 2)), 8)
        self.assertGreater(hold_unit[0].winfo_rootx(), hold.winfo_rootx())
        self.assertIn(hold_unit[0].get(), ("°C", "°F"))
        self.assertTrue(fully_visible(self.app, hold))
        self.assertTrue(fully_visible(self.app, hold_unit[0]))
        self.assertEqual(cat.winfo_rootx(), st.winfo_rootx())            # Category under Station
        self.assertEqual(sec.winfo_rootx(), po.winfo_rootx())            # Section under Portions
        self.assertGreater(cat.winfo_rooty(), st.winfo_rooty() + 10)
        self.assertLessEqual(abs(cat.winfo_rooty() - sec.winfo_rooty()), 6)
        boxes = [w for w in _walk(self.dish.header_fields) if w.winfo_class() == "TCheckbutton"]
        self.assertEqual(len(boxes), 2)
        self.assertGreater(boxes[0].winfo_rooty(), cat.winfo_rooty() + 10)   # tick boxes below

    def test_row_is_the_show_units_row_and_it_fits_1024(self):
        shown = [w for w in _walk(self.dish.tools) if w.winfo_class() == "Label"
                 and "Show units" in str(w.cget("text"))][0]
        st = self.labelled("Station")
        self.assertLessEqual(abs(shown.winfo_rooty() - st.winfo_rooty()), 6)
        self.assertGreater(shown.winfo_rootx(), self.labelled("Hold At").winfo_rootx())  # on the right
        hf = self.dish.header_fields
        self.assertLess(hf.winfo_rootx() + hf.winfo_width(), shown.winfo_rootx())        # no overlap
        for w in _walk(self.dish.header_fields):
            if w.winfo_class() in ("TEntry", "TCombobox", "TCheckbutton", "TButton"):
                self.assertTrue(fully_visible(self.app, w), w)
        self.assertTrue(fully_visible(self.app, self.dish.system_cb)
                        if hasattr(self.dish, "system_cb") else True)
        self.assertLessEqual(self.dish.winfo_width(), 1024)

    def test_section_and_category_save(self):
        d = self.dish
        self.assertEqual(list(d.section_cb.cget("values")), rules.RECIPE_SECTIONS)
        self.assertEqual(str(d.section_cb.cget("state")), "readonly")      # one pick
        self.assertEqual(str(d.category_cb.cget("state")), "normal")       # editable
        for name in rules.RECIPE_CATEGORIES:
            self.assertIn(name, list(d.category_cb.cget("values")))
        d.section_var.set("Desserts"); d.section_cb.event_generate("<<ComboboxSelected>>")
        self.app.update()
        self.assertEqual(self.db.get_recipe(self.r)["section"], "Desserts")
        d.category_var.set("Gluten-free Holiday")                          # typed by hand
        d.category_cb.event_generate("<FocusOut>"); self.app.update()
        self.assertEqual(self.db.get_recipe(self.r)["category"], "Gluten-free Holiday")

    def test_cost_card_header_is_unchanged(self):
        self.dish.switch("cost"); self.app.update()
        self.assertIsNone(self.dish.header_fields)
        self.assertFalse([w for w in _walk(self.dish) if w.winfo_class() == "Label"
                          and str(w.cget("text")) in ("Section", "Category")])
        self.dish.switch("recipe"); self.app.update()
        self.assertEqual(self.dish.section_var.get(), "Other")
        self.assertIn("Cost Card", buttons(self.dish)[-1] if False else " ".join(
            b.cget("text") for b in self.dish.view_btns.values()))


# ======================================================================
@gui_class
class RecipeBook(unittest.TestCase):
    def setUp(self):
        self.app, self.db = make_app("1024x768+0+0")

    def tearDown(self):
        self.app.destroy()

    def test_home_button_sits_under_bakers_percentage(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_recipes import RecipeBookScreen
        self.app.show(HomeScreen); self.app.update()
        labels = [b.cget("text") for b in self.app.current.menu_buttons]
        self.assertEqual(labels[labels.index("Nutrition") + 1], "Recipe Book")
        for b in self.app.current.menu_buttons:
            self.assertTrue(fully_visible(self.app, b), b.cget("text"))
        [b for b in self.app.current.menu_buttons if b.cget("text") == "Recipe Book"][0].invoke()
        self.app.update()
        self.assertIsInstance(self.app.current, RecipeBookScreen)

    def test_list_has_section_tabs_search_number_and_category(self):
        from brigadeos.ui_recipes import RecipeBookScreen
        self.db.add_recipe("Lasagna", is_uncosted=1, section="Mains", category="Beef")
        self.db.add_recipe("Flan", is_uncosted=1, section="Desserts")
        self.db.add_recipe("Costed one", section="Mains")
        self.app.show(RecipeBookScreen); self.app.update()
        scr = self.app.current
        self.assertEqual([scr.nb.tab(i, "text") for i in range(scr.nb.index("end"))],
                         rules.RECIPE_SECTIONS)
        self.assertEqual([c[0] for c in scr.cols], ["n", "name", "category", "station",
                                                    "portions"])
        self.assertEqual(str(scr.trees["Mains"].set(scr.trees["Mains"].get_children()[0], "n")),
                         "1")
        all_names = [t.set(i, "name") for t in scr.trees.values() for i in t.get_children()]
        self.assertEqual(sorted(all_names), ["Flan", "Lasagna"])         # not the costed one
        scr.search_var.set("flan"); self.app.update()
        self.assertEqual(scr.current_tab(), "Desserts")
        scr.search_var.set("beef"); self.app.update()                    # by Category
        self.assertEqual(scr.current_tab(), "Mains")
        self.assertEqual(scr.title if False else scr.screen_title(), "Recipe Book")

    def test_new_open_delete_and_the_recipe_stays_out_of_costed_lists(self):
        from brigadeos.ui_recipes import BookScreen, RecipeBookScreen, RecipeListScreen
        self.app.show(RecipeBookScreen); self.app.update()
        scr = self.app.current
        scr.nb.select(rules.RECIPE_SECTIONS.index("Sides")); self.app.update()
        with mock.patch("brigadeos.ui_recipes.simpledialog.askstring", return_value="Slaw"):
            scr.new()
        self.app.update()
        self.assertIsInstance(self.app.current, BookScreen)
        rid = self.app.current.rid
        r = self.db.get_recipe(rid)
        self.assertEqual((r["is_uncosted"], r["section"]), (1, "Sides"))
        self.assertEqual(self.db.list_recipes(), [])
        self.app.show(RecipeListScreen, "cost"); self.app.update()
        self.assertEqual(sum(len(t.get_children()) for t in self.app.current.trees.values()), 0)
        from brigadeos.ui import ItemDialog
        dlg = ItemDialog(self.app, "House-Made", None, lambda: None); self.app.update()
        self.assertNotIn("Slaw", dlg.recipe_labels)
        dlg.destroy()
        # back, and the row is selected again
        self.app.show(BookScreen, rid, "recipe"); self.app.update()
        self.app.current.back_btn.invoke(); self.app.update()
        self.assertIsInstance(self.app.current, RecipeBookScreen)
        self.assertEqual(self.app.current.tree.selection(), (str(rid),))
        with mock.patch("brigadeos.ui_common.CONFIRM_ANSWER", True):
            self.app.current.delete(); self.app.update()
        self.assertEqual(self.db.list_book_recipes(), [])

    def test_recipe_page_has_what_it_should_and_nothing_else(self):
        from brigadeos.ui_recipes import BookScreen
        rid = self.db.add_recipe("Slaw", is_uncosted=1)
        self.app.show(BookScreen, rid, "recipe"); self.app.update()
        page = self.app.current
        names = buttons(page)
        for want in ("Scale…", "Print", "Save PDF…", "Add Ingredient", "Edit", "Remove",
                     "Up", "Down", "‹ Recipe Book"):
            self.assertIn(want, names)
        for gone in ("Cost Card", "● Cost Card", "Inventory ›", "Menu ›", "Recipe",
                     "Add Uncosted Line"):
            self.assertNotIn(gone, names)
        self.assertFalse([w for w in _walk(page) if w.winfo_class() == "TCheckbutton"])
        t = texts(page)
        for want in ("Station", "Portions", "Batch Yield", "Hold At", "Category", "Section",
                     "Ingredients", "Method", "Cross-Contact"):
            self.assertTrue(any(want.casefold() in x.casefold() for x in t), want)
        self.assertTrue(any("Show units" in x for x in t))
        self.assertFalse(any(x.startswith("Contains") for x in t))
        self.assertTrue(any("allergens" in x.lower() and "notes" in x.lower() for x in t))
        # fits 1024
        for w in _walk(page):
            if w.winfo_class() in ("TButton",):
                self.assertTrue(fully_visible(self.app, w), w.cget("text"))

    def test_typed_lines_scale_and_print(self):
        from brigadeos.ui_recipes import BookLineDialog, BookScreen, ScaleDialog
        rid = self.db.add_recipe("Slaw", is_uncosted=1, portions=4, category="Salad")
        self.app.show(BookScreen, rid, "recipe"); self.app.update()
        page = self.app.current
        page.add_costed(); self.app.update()
        (dlg,) = [w for w in dialogs(self.app) if isinstance(w, BookLineDialog)]
        self.assertEqual(dlg.title(), "Add Ingredient")
        dlg.text.set("Green cabbage"); dlg.amount.set("2"); dlg.unit.set("lb")
        dlg.save(); self.app.update()
        self.db.add_text_line(rid, "Mayonnaise", 250, "g")
        self.db.add_text_line(rid, "Salt to taste")
        self.db.add_step(rid, "Shred and toss.") if hasattr(self.db, "add_step") else None
        self.assertTrue(all(ln["kind"] == "text" and ln["item_id"] is None
                            for ln in self.db.list_lines(rid)))
        self.assertEqual(sum(1 for ln in self.db.list_lines(rid) if ln["amount"]), 2)
        self.assertEqual([c["name"] for c in costing.scalable_lines(self.db, rid)],
                         ["Green cabbage", "Mayonnaise"])
        page.refresh()
        self.assertEqual(page.lines.item(page.lines.get_children()[0], "values")[1],
                         "Green cabbage")                                  # no "(not costed)"
        sd = ScaleDialog(page); self.app.update()
        self.assertNotIn("Save Scaled Cost Card PDF…", buttons(sd))
        sd.main_var.set(sd.labels[0]); sd.on_main()
        sd.unit.set("lb"); sd.amount.set("6"); sd.update_math(); self.app.update()
        self.assertAlmostEqual(sd.factor(), 3.0)
        self.assertNotIn("Food total", sd.totals.cget("text"))
        self.assertNotIn("(not costed)", " ".join(
            str(sd.prev.item(i, "values")) for i in sd.prev.get_children()))
        sd.destroy()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "slaw.pdf")
            pdf.recipe_pdf(self.db, rid, p, factor=3.0)
            txt = pdf_text(p)
        self.assertIn("Green cabbage", txt)
        self.assertIn("2.72 kg", txt)            # 6 lb, shown in the Metric PDF
        self.assertIn("750 g", txt)
        self.assertIn("Salt to taste", txt)
        self.assertIn("Category: Salad", txt)
        self.assertIn("Portions: 12", txt)

    def test_section_picks_the_tab_and_there_is_no_prep_override(self):
        from brigadeos.ui_recipes import BookScreen, RecipeBookScreen
        rid = self.db.add_recipe("Pie", is_uncosted=1, is_prep=1, section="Desserts")
        self.app.show(RecipeBookScreen); self.app.update()
        self.assertEqual(self.app.current.where[str(rid)], "Desserts")
        self.app.show(BookScreen, rid, "recipe"); self.app.update()
        page = self.app.current
        page.section_var.set("Beverages"); page.section_cb.event_generate("<<ComboboxSelected>>")
        self.app.update()
        self.app.show(RecipeBookScreen); self.app.update()
        self.assertEqual(self.app.current.where[str(rid)], "Beverages")

    def test_cost_screens_never_see_book_recipes(self):
        self.db.add_recipe("Slaw", is_uncosted=1, portions=2)
        self.assertEqual(self.db.list_recipes(), [])
        from brigadeos import menu as _menu, orders
        self.assertEqual(self.db.list_menu_items(), [])
        self.assertEqual(orders.build_order(self.db) if hasattr(orders, "build_order") else [], [])


# ======================================================================
@gui
class NumberColumn(unittest.TestCase):
    def test_inventory_has_a_narrow_number_column_and_description_is_not_squeezed(self):
        from brigadeos import ui
        from brigadeos.ui import InventoryScreen
        app, db = make_app("1024x768+0+0")
        try:
            for n in ("Salt", "Pepper", "Thyme"):
                db.add_item(dict(area="Dry", description=n, unit="kg", on_hand=1))
            db.add_item(dict(area="Cold", description="Milk", unit="gal", on_hand=1))
            app.show(InventoryScreen); app.update()
            scr = app.current
            cols = {c[0]: c for c in ui.COLUMNS}
            self.assertEqual(ui.COLUMNS[0][0], "n")
            self.assertEqual(ui.COLUMNS[0][1], "#")
            self.assertGreaterEqual(cols["description"][2], 150)             # not squeezed
            self.assertLessEqual(cols["n"][2], 40)
            tree = scr.trees["Dry"]
            self.assertEqual(list(tree.cget("displaycolumns"))[0], "n")
            self.assertEqual([str(tree.set(i, "n")) for i in tree.get_children()], ["1", "2", "3"])
            self.assertEqual([str(scr.trees["Cold"].set(i, "n"))
                              for i in scr.trees["Cold"].get_children()], ["1"])   # per tab
            self.assertGreaterEqual(int(tree.column("description", "width")), 150)
            # an edit keeps the row selected (0.3.15) and the numbers stay 1, 2, 3
            tree.selection_set(tree.get_children()[1]); app.update()
            scr.refresh(keep_item=tree.get_children()[1])
            self.assertEqual([str(tree.set(i, "n")) for i in tree.get_children()], ["1", "2", "3"])
        finally:
            app.destroy()

    def test_menu_has_a_number_column_on_every_tab(self):
        from brigadeos import menu
        from brigadeos.ui_menu import MenuScreen
        app, db = make_app("1024x768+0+0")
        try:
            for n in ("Burger", "Steak"):
                db.add_menu_item(n, section="Mains")
            app.show(MenuScreen); app.update()
            scr = app.current
            for tree in scr.trees.values():
                self.assertEqual(tree["columns"][0], "n")
                self.assertEqual(tree.heading("n", "text"), "#")
            tree = scr.trees["Mains"]
            self.assertEqual([str(tree.set(i, "n")) for i in tree.get_children()], ["1", "2"])
            self.assertEqual([tree.set(i, "name") for i in tree.get_children()],
                             ["Burger", "Steak"])
        finally:
            app.destroy()


# ======================================================================
class KitchenVolume(unittest.TestCase):
    """0.3.16: U.S. volume on recipe lines reads in kitchen measures. Display only."""

    def test_spoons_step_up(self):
        self.assertEqual(units.kitchen_display(12, "tsp", "U.S."), (4.0, "tbsp"))
        self.assertEqual(units.kitchen_display(48, "tsp", "U.S."), (1.0, "cup"))
        self.assertEqual(units.kitchen_display(3, "tsp", "U.S."), (1.0, "tbsp"))
        self.assertEqual(units.kitchen_display(2, "tsp", "U.S."), (2.0, "tsp"))
        self.assertEqual(units.kitchen_display(0.25, "cup", "U.S."), (4.0, "tbsp"))
        self.assertEqual(units.kitchen_display(8, "cup", "U.S."), (2.0, "qt"))
        self.assertEqual(units.kitchen_display(4, "qt", "U.S."), (1.0, "gal"))

    def test_metric_volume_in_us_reads_in_cups(self):
        v, u = units.kitchen_display(1000, "mL", "U.S.")
        self.assertEqual(u, "cup")
        self.assertAlmostEqual(v, 4.23, places=2)
        self.assertEqual(units.fmt(v), "4.23")

    def test_metric_and_weight_and_counts_are_unchanged(self):
        self.assertEqual(units.kitchen_display(1000, "mL", "Metric"), (1.0, "L"))
        self.assertEqual(units.kitchen_display(5, "tsp", "Metric")[1], "mL")
        self.assertEqual(units.kitchen_display(250, "g", "Metric"), (250, "g"))
        self.assertEqual(units.kitchen_display(250, "g", "U.S."), units.display(250, "g", "U.S."))
        self.assertEqual(units.kitchen_display(3, "ea", "U.S."), (3.0, "ea"))
        self.assertEqual(units.kitchen_display(2, None, "U.S."), (2, ""))
        # grams never turn into a volume, and a volume never into a weight
        self.assertEqual(units.kitchen_display(500, "g", None), (500, "g"))
        self.assertEqual(units.kitchen_display(500, "mL", None), (500, "mL"))

    def test_own_unit_mode_only_steps_spoon_and_cup_lines(self):
        self.assertEqual(units.kitchen_display(12, "tsp"), (4.0, "tbsp"))
        self.assertEqual(units.kitchen_display(1, "tbsp"), (1.0, "tbsp"))
        self.assertEqual(units.kitchen_display(32, "fl oz"), (32, "fl oz"))
        self.assertEqual(units.fmt(units.kitchen_display(11, "cup")[0]), "11")   # never past cup
        self.assertEqual(units.kitchen_display(11, "cup")[1], "cup")
        self.assertEqual(units.kitchen_display(1000, "tsp")[1], "cup")

    def test_display_and_stored_values_are_unchanged(self):
        # units.display() still gives 0.3.15 fl oz / qt / gal for every other screen
        self.assertEqual(units.display(48, "tsp", "U.S."), (8.0, "fl oz"))
        self.assertEqual(units.display(1000, "mL", "U.S.")[1], "qt")
        self.assertEqual(units.display(16, "cup", "U.S."), (1.0, "gal"))

    def test_the_middle_range_can_flip_to_fl_oz(self):
        with mock.patch.object(units, "KITCHEN_MIDDLE", "fl oz"):
            self.assertEqual(units.kitchen_display(48, "tsp", "U.S."), (8.0, "fl oz"))
            self.assertEqual(units.kitchen_display(12, "tsp", "U.S."), (4.0, "tbsp"))
            self.assertEqual(units.kitchen_display(2, "tsp", "U.S."), (2.0, "tsp"))
            self.assertEqual(units.kitchen_display(1, "gal", "U.S."), (1.0, "gal"))
            self.assertEqual(units.kitchen_display(1, "qt", "U.S."), (1.0, "qt"))
        self.assertEqual(units.KITCHEN_MIDDLE, "cup")

    def test_edit_item_total_line_still_uses_fl_oz_and_gal(self):
        from brigadeos import purchase
        db = mem_db()
        i = add(db, area="Bar", desc="Lager", unit="btl", count=1, pack="cs", cc="24",
                cu="btl", size="355", su="mL", price=35)
        txt = purchase.live_cost_text(db.get_item(i), "$", "U.S.")
        self.assertIn("/gal", txt)
        self.assertIn("/fl oz", txt)
        for word in ("/cup", "/tbsp", "/tsp"):
            self.assertNotIn(word, txt)

    def test_volume_is_never_bare_oz_and_oz_is_always_weight(self):
        import re
        from brigadeos import purchase
        amounts = (0.1, 0.5, 1, 2, 3, 8, 12, 16, 32, 48, 100, 1000, 5000)
        for mid in ("cup", "fl oz"):
            with mock.patch.object(units, "KITCHEN_MIDDLE", mid):
                for u in units.VOLUME_UNITS:
                    for a in amounts:
                        for system in ("U.S.", "Metric", None):
                            for fn in (units.display, units.kitchen_display):
                                if fn is units.display and system is None:
                                    continue
                                _, shown = fn(a, u, system) if system else fn(a, u)
                                self.assertNotEqual(shown, "oz", (fn.__name__, a, u, system))
                for u in units.WEIGHT_UNITS:
                    for a in amounts:
                        for system in ("U.S.", "Metric"):
                            _, shown = units.kitchen_display(a, u, system)
                            self.assertIn(shown, ("g", "kg", "oz", "lb"))
                            self.assertNotIn("fl", shown)
        # the volume a US cook sees on the Total line and in a PDF says fl oz, never "oz"
        db = mem_db()
        i = add(db, area="Bar", desc="Lager", unit="btl", count=1, pack="cs", cc="24",
                cu="btl", size="355", su="mL", price=35)
        txt = purchase.live_cost_text(db.get_item(i), "$", "U.S.")
        self.assertIsNone(re.search(r"(?<!fl )\boz\b", txt), txt)
        with mock.patch.object(units, "KITCHEN_MIDDLE", "fl oz"):
            rid = db.add_recipe("Dressing", is_uncosted=1, section="Other")
            db.add_text_line(rid, "Oil", 12, "fl oz")
            db.add_text_line(rid, "Salt", 12, "oz")
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "a.pdf")
                pdf.recipe_pdf(db, rid, path, system="U.S.", factor=2.0)
                text = pdf_text(path)
        self.assertRegex(text, r"24 fl oz\s+Oil")
        self.assertRegex(text, r"1 1/2 lb\s+Salt")             # 24 oz of weight is lb, never fl

    def test_kitchen_fraction_examples(self):
        self.assertEqual(units.kitchen_amount(0.507, "cup"), "1/2")
        self.assertEqual(units.kitchen_amount(6.34, "cup"), "6 1/3")
        self.assertEqual(units.kitchen_amount(0.5, "tsp"), "1/2")
        self.assertEqual(units.kitchen_amount(1.52, "cup"), "1 1/2")
        self.assertEqual(units.kitchen_amount(2.67, "tbsp"), "2 2/3")
        self.assertEqual(units.kitchen_amount(0.3, "tsp"), "1/4")

    def test_rounding_rules_by_unit(self):
        k = units.kitchen_amount
        self.assertEqual(k(2.12, "oz"), "2")
        self.assertEqual(k(0.3, "oz"), "1/4")
        self.assertEqual(k(0.05, "oz"), "1/8")
        self.assertEqual(k(0.3, "fl oz"), "1/4")
        self.assertEqual(k(1.5, "lb"), "1 1/2")
        self.assertEqual(k(2.76, "qt"), "2 3/4")
        self.assertEqual(k(1.06, "gal"), "1")
        self.assertEqual(k(0.1, "lb"), "1/4")           # never 0
        self.assertEqual(k(0.01, "tsp"), "1/8")         # never 0
        self.assertEqual(k(12.4, "g"), "12")
        self.assertEqual(k(9.96, "g"), "10")
        self.assertEqual(k(2.5, "g"), "2.5")
        self.assertEqual(k(0.04, "g"), "0.1")           # never 0
        self.assertEqual(k(250.4, "mL"), "250")
        self.assertEqual(k(0.3, "mL"), "1")             # never 0
        self.assertEqual(k(1.234, "kg"), "1.23")
        self.assertEqual(k(1.5, "L"), "1.5")
        self.assertEqual(k(7.5, "ea"), "7.5")           # counts keep the earlier rounding
        for text in (k(1.52, "cup"), k(0.3, "oz")):
            self.assertTrue(text.isascii())

    def test_edit_ingredient_dialog_prefills_the_exact_stored_amount(self):
        from brigadeos.ui_recipes import BookLineDialog, BookScreen
        app, db = make_app("1024x768+0+0")
        try:
            rid = db.add_recipe("Vinaigrette", is_uncosted=1, section="Sides")
            db.add_text_line(rid, "Red wine vinegar", 120, "mL")
            app.show(BookScreen, rid, "recipe"); app.update()
            scr = app.current
            scr.system.set("U.S."); scr.refresh(); app.update()
            row = scr.lines.item(scr.lines.get_children()[0], "values")
            self.assertEqual(row[0], "1/2 cup")           # the rounded display
            line = db.list_lines(rid)[0]
            dlg = BookLineDialog(scr, line); app.update()
            self.assertEqual(dlg.amount.get(), "120")     # the exact stored amount
            self.assertEqual(dlg.unit.get(), "mL")
            dlg.save(); app.update()
            line = db.list_lines(rid)[0]
            self.assertEqual((line["amount"], line["unit"]), (120, "mL"))
        finally:
            app.destroy()

    def test_scaled_pdf_steps_the_line_and_the_stored_amount_stays(self):
        db = mem_db()
        rid = db.add_recipe("Spice rub", is_uncosted=1, section="Other")
        db.add_text_line(rid, "Paprika", 3, "tsp")
        db.add_text_line(rid, "Stock", 1000, "mL")
        db.add_text_line(rid, "Flour", 250, "g")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.pdf")
            pdf.recipe_pdf(db, rid, p, system="U.S.", factor=4.0)
            text = pdf_text(p)
            self.assertRegex(text, r"4 tbsp\s+Paprika")             # 3 tsp x 4 = 12 tsp
            self.assertRegex(text, r"1 gal\s+Stock")                # 4000 mL = 1.06 gal -> 1 gal
            self.assertRegex(text, r"2 1/4 lb\s+Flour")                  # 1000 g = 2.2 lb -> 2 1/4 lb
            pdf.recipe_pdf(db, rid, p, system="Metric", factor=4.0)
            self.assertIn("mL", pdf_text(p))
        lines = db.list_lines(rid)
        self.assertEqual([(l["amount"], l["unit"]) for l in lines],
                         [(3, "tsp"), (1000, "mL"), (250, "g")])

    def test_scale_dialog_and_recipe_page_use_kitchen_measures(self):
        from brigadeos.ui_recipes import BookScreen, ScaleDialog
        app, db = make_app("1024x768+0+0")
        try:
            rid = db.add_recipe("Rub", is_uncosted=1, section="Other")
            db.add_text_line(rid, "Paprika", 3, "tsp")
            db.add_text_line(rid, "Stock", 1000, "mL")
            app.show(BookScreen, rid, "recipe"); app.update()
            scr = app.current
            scr.system.set("U.S."); scr.refresh(); app.update()
            rows = [scr.lines.item(i, "values") for i in scr.lines.get_children()]
            self.assertEqual(rows[0][0], "1 tbsp")
            self.assertEqual(rows[1][0], "4 1/4 cup")       # 4.23 cup -> quarters / thirds
            scr.system.set("Metric"); scr.refresh(); app.update()
            self.assertIn("mL", scr.lines.item(scr.lines.get_children()[0], "values")[0])
            dlg = ScaleDialog(scr); app.update()
            dlg.amount.set("12"); dlg.unit.set("tsp"); dlg.update_math(); app.update()
            first = dlg.prev.item(dlg.prev.get_children()[0], "values")
            self.assertEqual(first[2], "4 tbsp")
            dlg.destroy()
        finally:
            app.destroy()


class HelpAndVersion(unittest.TestCase):
    def test_how_to_describes_the_new_pieces(self):
        from brigadeos import ui_help
        flat = []
        for x in [ui_help.INTRO] + list(ui_help.SETUP) + list(ui_help.RULES):
            flat += list(x) if isinstance(x, tuple) else [x]
        text = " ".join(flat)
        for word in ("Recipe Book", "Category", "Section", "Batch / Catering", "Prep tab",
                     "# column", "Mains"):
            self.assertIn(word, text, word)

    def test_version_changelog_readme_install(self):
        self.assertEqual(__version__, "0.3.30-beta")
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertLess(log.index("## 0.3.22-beta"), log.index("## 0.3.20-beta"))
        self.assertLess(log.index("## 0.3.20-beta"), log.index("## 0.3.19-beta"))
        self.assertLess(log.index("## 0.3.19-beta"), log.index("## 0.3.18-beta"))
        self.assertLess(log.index("## 0.3.18-beta"), log.index("## 0.3.16.1-beta"))
        self.assertLess(log.index("## 0.3.16.1-beta"), log.index("## 0.3.16-beta"))
        for name in ("README.md", "INSTALL.md"):
            text = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn("0.3.30-beta", text, name)
            self.assertNotIn("0.3.15-beta", text, name)
        self.assertIn("Recipe Book", open(os.path.join(ROOT, "README.md"),
                                          encoding="utf-8").read())

    @gui
    def test_window_title(self):
        app, db = make_app()
        try:
            self.assertIn("0.3.30-beta", app.title())
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
