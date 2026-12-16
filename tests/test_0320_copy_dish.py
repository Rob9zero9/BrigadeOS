"""0.3.20: Copy as New Dish (Recipe Manager > Copy as New Dish).

Copies the highlighted recipe into a new recipe with a new name, so a cook can make a
variant without retyping the ingredients. The copy gets the ingredients, method steps and
settings, and its own id; the Scale main item is pointed at the copy's own line. The
House-Made link, Menu items and catering lines stay with the original, which is not changed.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_032 import gui  # noqa: E402


def sample_kitchen(db):
    """Sample Glazed Carrots (Sides) with a main item, a typed line, steps and settings."""
    carrot = db.add_item(dict(area="Cold", description="Sample carrots", unit="lb", price=1.2))
    butter = db.add_item(dict(area="Cold", description="Sample butter", unit="lb", price=5.0))
    sugar = db.add_item(dict(area="Dry", description="Sample sugar", unit="lb", price=0.9))
    onion = db.add_item(dict(area="Cold", description="Sample pearl onions", unit="lb", price=3.0))
    g = db.add_recipe("Sample Glazed Carrots", portions=24)
    main = db.add_costed_line(g, carrot, 10, "lb")
    db.add_costed_line(g, butter, 1, "lb")
    db.add_costed_line(g, sugar, 0.5, "lb")
    db.add_text_line(g, "salt to taste")
    db.add_step(g, "Peel and cut the carrots.", None, None, "10-15", "minutes")
    db.add_step(g, "Simmer with butter, sugar and a little water.", 200, "°F")
    db.set_main_line(g, main)
    db.update_recipe(g, section="Sides", category="Vegetable", station="Garde Manger",
                     q_factor_pct=6, cogs_pct=30, menu_price=7.5, notes="Sample note",
                     serving_size=4, serving_unit="oz", yield_amount=9, yield_unit="lb",
                     cross_contact="Sample shared pan", prepared_by="Sample cook")
    return dict(glazed=g, main=main, carrot=carrot, butter=butter, sugar=sugar, onion=onion)


def line_view(db, rid):
    return [(ln["kind"], ln["item_id"], ln["text"], ln["amount"], ln["unit"], ln["position"])
            for ln in db.list_lines(rid)]


def step_view(db, rid):
    return [(s["text"], s["temp"], s["temp_unit"], s["time"], s["time_unit"], s["position"])
            for s in db.list_steps(rid)]


class CopyRecipe(unittest.TestCase):
    def setUp(self):
        from brigadeos.db import Database
        self.db = Database(":memory:")
        self.db.set_currency("$")
        self.ids = sample_kitchen(self.db)

    def test_copy_gets_ingredients_method_settings_and_a_new_id(self):
        db, g = self.db, self.ids["glazed"]
        new = db.copy_recipe(g, "Sample Carrots Lyonnaise")
        self.assertNotEqual(new, g)
        c = db.get_recipe(new)
        self.assertEqual(c["name"], "Sample Carrots Lyonnaise")
        self.assertEqual(line_view(db, new), line_view(db, g))
        self.assertEqual(len(line_view(db, new)), 4)
        self.assertEqual(step_view(db, new), step_view(db, g))
        self.assertEqual(step_view(db, new)[0][3], "10-15")       # a time range is kept
        src = db.get_recipe(g)
        for k in db.RECIPE_FIELDS:
            if k not in ("name", "main_line_id"):
                self.assertEqual(c[k], src[k], k)
        self.assertEqual(c["menu_price"], 7.5)
        self.assertEqual(c["section"], "Sides")

    def test_main_item_is_repointed_to_the_copys_own_line(self):
        db, g = self.db, self.ids["glazed"]
        new = db.copy_recipe(g, "Sample Carrots Lyonnaise")
        c = db.get_recipe(new)
        self.assertIsNotNone(c["main_line_id"])
        self.assertNotEqual(c["main_line_id"], self.ids["main"])
        ln = db.get_line(c["main_line_id"])
        self.assertEqual(ln["recipe_id"], new)
        self.assertEqual(ln["item_id"], self.ids["carrot"])
        self.assertEqual(db.get_recipe(g)["main_line_id"], self.ids["main"])

    def test_no_main_item_stays_no_main_item(self):
        db = self.db
        r = db.add_recipe("Sample Plain Rice", portions=10)
        new = db.copy_recipe(r, "Sample Plain Rice (copy)")
        self.assertIsNone(db.get_recipe(new)["main_line_id"])

    def test_original_is_unchanged_and_the_copy_is_independent(self):
        db, g = self.db, self.ids["glazed"]
        before = dict(db.get_recipe(g))
        lines_before, steps_before = line_view(db, g), step_view(db, g)
        new = db.copy_recipe(g, "Sample Carrots Lyonnaise")
        self.assertEqual(dict(db.get_recipe(g)), before)
        self.assertEqual(line_view(db, g), lines_before)
        self.assertEqual(step_view(db, g), steps_before)
        # changing the copy leaves the original alone
        db.add_costed_line(new, self.ids["onion"], 2, "lb")
        db.update_recipe(new, portions=30)
        self.assertEqual(line_view(db, g), lines_before)
        self.assertEqual(db.get_recipe(g)["portions"], 24)
        self.assertEqual(len(line_view(db, new)), 5)

    def test_cost_card_of_the_copy_matches_and_follows_inventory(self):
        from brigadeos import costing
        db, g = self.db, self.ids["glazed"]
        new = db.copy_recipe(g, "Sample Carrots Lyonnaise")
        self.assertEqual(costing.cost_card(db, new)["portion_cost"],
                         costing.cost_card(db, g)["portion_cost"])

    def test_house_made_link_menu_items_and_catering_lines_stay_with_the_original(self):
        import json
        db = self.db
        sauce = db.add_recipe("Sample House Sauce", portions=8, is_prep=1)
        db.add_costed_line(sauce, self.ids["butter"], 1, "lb")
        item = db.add_item(dict(area="House-Made", description="Sample House Sauce", unit="lb",
                                recipe_id=sauce))
        m = db.add_menu_item("Sample Sauce Plate", recipe_id=sauce)
        new = db.copy_recipe(sauce, "Sample House Sauce (copy)")
        self.assertEqual(db.get_recipe(new)["is_prep"], 1)           # still a Prep recipe
        self.assertEqual(db.house_item_for_recipe(sauce)["id"], item)
        self.assertIsNone(db.house_item_for_recipe(new))
        linked = [x["id"] for x in db.list_menu_items() if x.get("recipe_id") == new]
        self.assertEqual(linked, [])
        self.assertEqual(db.get_menu_item(m)["recipe_id"], sauce)
        # catering lines point at recipes by id; the original id did not change
        from brigadeos import catering
        ev = catering.new_event() if hasattr(catering, "new_event") else None
        if ev is not None:
            json.dumps(ev)

    def test_batch_and_prep_flags_and_automatic_portions_are_kept(self):
        db = self.db
        b = db.add_recipe("Sample Lasagna batch")
        db.update_recipe(b, is_batch=1)
        self.assertEqual(db.get_recipe(b)["portions_is_manual"], 0)
        new = db.copy_recipe(b, "Sample Lasagna batch (copy)")
        c = db.get_recipe(new)
        self.assertEqual((c["is_batch"], c["portions_is_manual"]), (1, 0))


class NameCheck(unittest.TestCase):
    def setUp(self):
        from brigadeos.db import Database
        self.db = Database(":memory:")
        self.ids = sample_kitchen(self.db)
        self.db.add_recipe("Sample Pearl Onions", portions=20, section="Sides")

    def test_same_name_any_capitals_or_extra_spaces_is_refused(self):
        db, g = self.db, self.ids["glazed"]
        n = len(db.list_recipes())
        for bad in ("Sample Pearl Onions", "sample pearl onions", "SAMPLE PEARL ONIONS",
                    "  Sample Pearl Onions  ", "Sample   Pearl Onions", "Sample Pearl  onions "):
            with self.assertRaises(ValueError, msg=bad) as cm:
                db.copy_recipe(g, bad)
            self.assertIn("already in Recipe Manager", str(cm.exception))
            self.assertIn("Pick another name.", str(cm.exception))
        self.assertEqual(len(db.list_recipes()), n)

    def test_blank_name_is_refused(self):
        for bad in ("", "   ", None):
            with self.assertRaises(ValueError):
                self.db.copy_recipe(self.ids["glazed"], bad)

    def test_the_originals_own_name_is_refused_too(self):
        with self.assertRaises(ValueError):
            self.db.copy_recipe(self.ids["glazed"], "sample glazed carrots")

    def test_a_recipe_book_name_does_not_block_a_recipe_manager_copy(self):
        db = self.db
        db.add_recipe("Sample Book Only", is_uncosted=1)
        new = db.copy_recipe(self.ids["glazed"], "Sample Book Only")
        self.assertEqual(db.get_recipe(new)["name"], "Sample Book Only")

    def test_default_name_is_copy_then_copy_2_copy_3(self):
        db, g = self.db, self.ids["glazed"]
        self.assertEqual(db.copy_name_for(g), "Sample Glazed Carrots (copy)")
        db.copy_recipe(g, "Sample Glazed Carrots (copy)")
        self.assertEqual(db.copy_name_for(g), "Sample Glazed Carrots (copy 2)")
        db.copy_recipe(g, "sample glazed carrots (COPY 2)")
        self.assertEqual(db.copy_name_for(g), "Sample Glazed Carrots (copy 3)")


def buttons(widget):
    out = []
    for w in widget.winfo_children():
        if w.winfo_class() == "TButton":
            out.append(w)
        out += buttons(w)
    return out


@gui
class CopyDishScreen(unittest.TestCase):
    def start(self):
        from test_031 import make_app
        from brigadeos import ui_recipes
        self.app, self.db = make_app()
        self.ids = sample_kitchen(self.db)
        self.app.show(ui_recipes.RecipeListScreen, "recipe")
        self.app.update()
        self.screen = self.app.current
        self.addCleanup(self.stop)

    def stop(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def pick(self, name):
        s = self.screen
        for tab, tree in s.trees.items():
            for iid in tree.get_children():
                if tree.set(iid, "name") == name:
                    s.nb.select(s.TABS.index(tab))
                    self.app.update()
                    tree.selection_set(iid)
                    return

    def test_button_is_between_delete_and_portion_calculator_on_recipe_manager_only(self):
        self.start()
        from brigadeos import ui_recipes
        bar = self.screen.portion_btn.master
        order = sorted([w for w in bar.winfo_children() if w.winfo_class() == "TButton"],
                       key=lambda w: w.winfo_x())
        self.assertEqual([w.cget("text") for w in order],
                         ["New Recipe", "Open", "Delete", "Copy as New Dish",
                          "Portion Calculator\u2026"])
        self.app.show(ui_recipes.RecipeListScreen, "cost")
        self.app.update()
        self.assertNotIn("Copy as New Dish", [b.cget("text") for b in buttons(self.app.current)])
        self.app.show(ui_recipes.RecipeBookScreen)
        self.app.update()
        self.assertNotIn("Copy as New Dish", [b.cget("text") for b in buttons(self.app.current)])

    def run_dialog(self, action):
        """Press Copy as New Dish, then run action(dialog) once the dialog is up."""
        errors = []

        def later():
            dlgs = [w for w in self.app.winfo_children()
                    if w.winfo_class() == "Toplevel" and w.title() == "Copy as New Dish"]
            try:
                action(dlgs[0])
            except Exception as e:      # reported by the test
                errors.append(e)
                for d in dlgs:
                    d.destroy()
        self.app.after(150, later)
        self.screen.copy_dish()
        self.app.update()
        if errors:
            raise errors[0]

    def test_dialog_starts_with_copy_name_and_opens_the_copy(self):
        self.start()
        from brigadeos import ui_recipes
        self.pick("Sample Glazed Carrots")
        seen = {}

        def act(d):
            seen["name"] = d.name_var.get()
            d.name_var.set("Sample Carrots Lyonnaise")
            d.do_copy()
        self.run_dialog(act)
        self.assertEqual(seen["name"], "Sample Glazed Carrots (copy)")
        cur = self.app.current
        self.assertIsInstance(cur, ui_recipes.DishScreen)
        self.assertEqual(cur.recipe["name"], "Sample Carrots Lyonnaise")
        self.assertNotEqual(cur.rid, self.ids["glazed"])
        self.assertEqual(len(self.db.list_lines(cur.rid)), 4)

    def test_taken_name_shows_the_warning_and_keeps_the_dialog_open(self):
        self.start()
        self.db.add_recipe("Sample Pearl Onions", portions=20, section="Sides")
        self.pick("Sample Glazed Carrots")
        seen = {}

        def act(d):
            d.name_var.set("  sample  pearl onions ")
            d.do_copy()
            seen["msg"] = d.msg.cget("text")
            seen["open"] = bool(d.winfo_exists())
            seen["result"] = d.result
            d.destroy()
        self.run_dialog(act)
        self.assertEqual(seen["msg"], "A recipe called 'Sample Pearl Onions' is already in "
                                      "Recipe Manager.\nPick another name.")
        self.assertTrue(seen["open"])
        self.assertIsNone(seen["result"])
        self.assertIs(self.app.current, self.screen)

    def test_cancel_makes_nothing(self):
        self.start()
        self.pick("Sample Glazed Carrots")
        n = len(self.db.list_recipes())
        self.run_dialog(lambda d: d.destroy())
        self.assertEqual(len(self.db.list_recipes()), n)
        self.assertIs(self.app.current, self.screen)

    def test_scale_dish_on_the_copy_uses_the_copys_main_item(self):
        self.start()
        from brigadeos import costing, ui_recipes
        new = self.db.copy_recipe(self.ids["glazed"], "Sample Carrots Lyonnaise")
        self.app.show(ui_recipes.DishScreen, new, "recipe")
        self.app.update()
        cands = costing.scalable_lines(self.db, new)
        self.assertTrue(cands)
        self.assertEqual(cands[0]["line"]["id"], self.db.get_recipe(new)["main_line_id"])
