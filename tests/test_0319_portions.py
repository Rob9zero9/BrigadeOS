"""0.3.19: Portion Calculator (Recipe Manager > Portion Calculator...).

Locked mockup (Dec 15): guests, recipe (the highlighted one), portion mode (Each / Pan cuts /
Scoop or weight), live cost from the Cost Card, Show me the math, Save PDF... and Print through
the same recipe PDF builder Scale... uses. The saved recipe never changes.
"""
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import portions  # noqa: E402
from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def pump(app, n=8):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def sample_recipes(db):
    """Three sample recipes that cost $40.00 a batch (Q-factor 0 so the math stays round)."""
    ea = db.add_item(dict(area="Cold", description="Sample chicken breast", unit="ea", price=0.75))
    ham = db.add_item(dict(area="Cold", description="Sample ham slice", unit="ea", price=0.25))
    noodle = db.add_item(dict(area="Dry", description="Sample lasagna noodles", unit="lb",
                              price=2.0))
    beef = db.add_item(dict(area="Cold", description="Sample ground beef", unit="lb", price=4.0))
    cheese = db.add_item(dict(area="Cold", description="Sample ricotta", unit="lb", price=4.0))
    pot = db.add_item(dict(area="Dry", description="Sample potatoes", unit="lb", price=1.0))
    butter = db.add_item(dict(area="Cold", description="Sample butter", unit="lb", price=5.0))
    cb = db.add_recipe("Sample Chicken Cordon Bleu", portions=40)
    db.add_costed_line(cb, ea, 40, "ea")
    db.add_costed_line(cb, ham, 40, "ea")
    db.update_recipe(cb, q_factor_pct=0, section="Mains")
    las = db.add_recipe("Sample Lasagna batch", portions=40)
    db.add_costed_line(las, noodle, 4, "lb")
    db.add_costed_line(las, beef, 5, "lb")
    db.add_costed_line(las, cheese, 3, "lb")
    db.update_recipe(las, q_factor_pct=0, yield_amount=15, yield_unit="lb", yield_is_manual=1,
                     is_batch=1)
    mash = db.add_recipe("Sample Mashed Potatoes", portions=40)
    db.add_costed_line(mash, pot, 15, "lb")
    db.add_costed_line(mash, butter, 5, "lb")
    db.update_recipe(mash, q_factor_pct=0, yield_amount=15, yield_unit="lb", yield_is_manual=1,
                     is_batch=1)
    return {"cordon": cb, "lasagna": las, "mash": mash, "chicken": ea}


def pan_named(item):
    return next(p for p in portions.hotel_pans() if p["item"] == item)


class Pans(unittest.TestCase):
    def test_default_cuts_full_half_third_only(self):
        self.assertEqual(portions.default_cuts(pan_named("Full medium")), 24)
        self.assertEqual(portions.default_cuts(pan_named("Half deep")), 12)
        self.assertEqual(portions.default_cuts(pan_named("Third, shallow")), 8)
        for other in ("Two-thirds, medium", "Fourth, deep", "Sixth, shallow", "Ninth, medium"):
            self.assertIsNone(portions.default_cuts(pan_named(other)), other)
        long_half = [p for p in portions.hotel_pans() if p["item"].startswith("Long half")]
        self.assertTrue(long_half)
        for p in long_half:
            self.assertIsNone(portions.default_cuts(p))

    def test_labels(self):
        self.assertEqual(portions.pan_label(pan_named("Full medium")), "Full medium (12 x 20 x 4)")
        s8 = next(s for s in portions.scoops() if s["item"] == "#8")
        self.assertEqual(portions.scoop_label(s8), "#8 scoop = 4 fl oz")
        self.assertEqual(portions.pan_words(pan_named("Half medium"), 5), "5 half pans")
        self.assertEqual(portions.pan_words(pan_named("Full deep"), 1), "1 full pan")


class PlanMath(unittest.TestCase):
    def setUp(self):
        from brigadeos.db import Database
        self.db = Database(":memory:")
        self.db.set_currency("$")
        self.ids = sample_recipes(self.db)

    def facts(self, key):
        return portions.recipe_facts(self.db, self.ids[key])

    def test_each_mockup_numbers(self):
        f = self.facts("cordon")
        self.assertEqual(f["portions"], 40)
        self.assertAlmostEqual(f["batch_cost"], 40.0)
        res = portions.plan(f, "120", portions.EACH)
        self.assertEqual(res["headline"], ["You need 120 pieces.", "Make 3 batches."])
        self.assertEqual(res["explain"][0], "120 guests, 1 piece each. One batch makes 40, so "
                                            "you make 3 batches.")
        self.assertEqual(res["cost_line"], "Food cost: $120.00 for 120 guests")
        self.assertEqual(res["per_guest_line"], "($1.00 per guest)")
        self.assertAlmostEqual(res["factor"], 3)
        self.assertIsNone(res["pans"])

    def test_each_part_batch_is_not_rounded(self):
        res = portions.plan(self.facts("cordon"), 100, portions.EACH)
        self.assertAlmostEqual(res["factor"], 2.5)
        self.assertIn("Make 2.5 batches.", res["headline"])
        self.assertAlmostEqual(res["total_cost"], 100.0)

    def test_pan_cuts_mockup_numbers(self):
        res = portions.plan(self.facts("lasagna"), 120, portions.PAN, pan=pan_named("Full medium"),
                            cuts="24", served="6", served_unit="oz")
        self.assertEqual(res["headline"], ["You need 5 full pans.", "Make 3 batches."])
        self.assertEqual(res["explain"][0], "120 guests / 24 cuts per full pan = 5 full pans.")
        self.assertEqual(res["explain"][1], "That is 45 lb of food on the plates. One batch "
                                            "makes 15 lb, so you make 3 batches.")
        self.assertEqual(res["cost_line"], "Food cost: $120.00 for 120 guests")
        self.assertEqual(res["pans"], 5)

    def test_pan_cuts_rounds_pans_up(self):
        res = portions.plan(self.facts("lasagna"), 121, portions.PAN, pan=pan_named("Full medium"),
                            cuts=24)
        self.assertEqual(res["pans"], 6)
        self.assertIn("rounded up to 6 full pans", res["explain"][0])
        # no piece weight typed: batches come from portions per batch
        self.assertAlmostEqual(res["factor"], 121 / 40)

    def test_pan_cuts_other_pan_needs_typed_cuts(self):
        with self.assertRaises(portions.PlanError) as cm:
            portions.plan(self.facts("lasagna"), 120, portions.PAN,
                          pan=pan_named("Two-thirds, medium"), cuts="")
        self.assertIn("cuts per pan", str(cm.exception))
        res = portions.plan(self.facts("lasagna"), 120, portions.PAN,
                            pan=pan_named("Two-thirds, medium"), cuts="15")
        self.assertEqual(res["pans"], 8)

    def test_scoop_weight_mockup_numbers(self):
        res = portions.plan(self.facts("mash"), 120, portions.SCOOP, pan=pan_named("Half medium"),
                            served="6", served_unit="oz", net="10", net_unit="lb",
                            scoop=next(s for s in portions.scoops() if s["item"] == "#8"))
        self.assertEqual(res["headline"], ["Each half pan gives 26 portions.",
                                           "You need 5 half pans.", "Make 3 batches."])
        self.assertEqual(res["explain"][0], "10 lb of food in a half pan = 160 oz. 160 oz / 6 oz "
                                            "= 26.67, rounded down to 26 portions per pan.")
        self.assertEqual(res["explain"][1], "120 guests / 26 portions per pan = 4.62, rounded "
                                            "up to 5 half pans.")
        self.assertIn("6.0 qt without spilling (Book of Yields 8e)", res["fit"])
        self.assertIn("A half medium pan holds", res["fit"])
        self.assertEqual(res["per_pan"], 26)
        self.assertAlmostEqual(res["factor"], 3)
        self.assertEqual(res["cost_line"], "Food cost: $120.00 for 120 guests")
        self.assertTrue(any("#8 scoop" in n for n in res["notes"]))

    def test_scoop_needs_both_weights(self):
        with self.assertRaises(portions.PlanError):
            portions.plan(self.facts("mash"), 120, portions.SCOOP, pan=pan_named("Half medium"),
                          served="", net="10")
        with self.assertRaises(portions.PlanError):
            portions.plan(self.facts("mash"), 120, portions.SCOOP, pan=pan_named("Half medium"),
                          served="6", net="")

    def test_math_steps_are_numbered_and_plain(self):
        res = portions.plan(self.facts("mash"), 120, portions.SCOOP, pan=pan_named("Half medium"),
                            served="6", served_unit="oz", net="10", net_unit="lb")
        titles = [t for t, _ in res["steps"]]
        self.assertEqual(titles, ["Step 1. Portions per pan.", "Step 2. Pans.",
                                  "Step 3. Food on the plates (EP).", "Step 4. Batches.",
                                  "Step 5. Will it fit?", "Step 6. Food cost."])
        flat = " ".join(" ".join(ls) for _, ls in res["steps"])
        self.assertIn("120 guests x 6 oz = 720 oz = 45 lb.", flat)
        self.assertIn("One batch costs $40.00 (from the recipe's Cost Card). 3 batches x "
                      "$40.00 = $120.00.", flat)
        self.assertIn("$120.00 / 120 guests = $1.00 per guest.", flat)

    def test_bad_guests(self):
        for bad in ("", "abc", "0", "-5", "2.5"):
            with self.assertRaises(portions.PlanError, msg=bad):
                portions.plan(self.facts("cordon"), bad, portions.EACH)
        with self.assertRaises(portions.PlanError):
            portions.plan(None, 10, portions.EACH)

    def test_cost_follows_ap_price_and_recipe_is_unchanged(self):
        before = dict(self.db.get_recipe(self.ids["cordon"]))
        lines_before = [dict(l) for l in self.db.list_lines(self.ids["cordon"])]
        res = portions.plan(self.facts("cordon"), 120, portions.EACH)
        self.assertAlmostEqual(res["total_cost"], 120.0)
        item = self.db.get_item(self.ids["chicken"])
        item["price"] = 1.75                   # AP price goes up $1.00 a piece
        self.db.update_item(self.ids["chicken"], item)
        res = portions.plan(self.facts("cordon"), 120, portions.EACH)
        self.assertAlmostEqual(res["total_cost"], 240.0)
        self.assertEqual(res["per_guest_line"], "($2.00 per guest)")
        after = dict(self.db.get_recipe(self.ids["cordon"]))
        self.assertEqual(before, after)
        self.assertEqual(lines_before, [dict(l) for l in self.db.list_lines(self.ids["cordon"])])


@gui
class RecipeManagerButton(unittest.TestCase):
    def test_button_next_to_delete_on_recipe_manager_only(self):
        from brigadeos.ui_recipes import RecipeBookScreen, RecipeListScreen
        app, db = make_app()
        try:
            sample_recipes(db)
            app.show(RecipeListScreen, "recipe")
            pump(app)
            scr = app.current
            b = scr.portion_btn
            self.assertEqual(b.cget("text"), "Portion Calculator\u2026")
            texts = [w.cget("text") for w in b.master.pack_slaves()
                     if w.winfo_class() == "TButton"]
            # 0.3.20: Copy as New Dish sits between Delete and Portion Calculator
            self.assertEqual(texts[:5], ["New Recipe", "Open", "Delete", "Copy as New Dish",
                                         "Portion Calculator\u2026"])
            app.show(RecipeListScreen, "cost")
            pump(app)
            self.assertIsNone(app.current.portion_btn)
            app.show(RecipeBookScreen)
            pump(app)
            self.assertIsNone(app.current.portion_btn)
        finally:
            app.destroy()

    def test_opens_with_the_highlighted_recipe(self):
        from brigadeos.ui_portions import PortionCalculatorScreen
        from brigadeos.ui_recipes import RecipeListScreen
        app, db = make_app()
        try:
            ids = sample_recipes(db)
            app.show(RecipeListScreen, "recipe")
            pump(app)
            scr = app.current
            scr.nb.select(scr.TABS.index(next(t for t in scr.TABS if "Batch" in t)))
            pump(app)
            tree = scr.tree
            tree.selection_set(str(ids["lasagna"]))
            pump(app)
            scr.portion_btn.invoke()
            pump(app)
            calc = app.current
            self.assertIsInstance(calc, PortionCalculatorScreen)
            self.assertEqual(calc.recipe_var.get(), "Sample Lasagna batch")
            self.assertEqual(calc.recipe_id(), ids["lasagna"])
        finally:
            app.destroy()


@gui
class CalculatorScreen(unittest.TestCase):
    def open(self, key="cordon", size="1024x768+0+0"):
        from brigadeos.ui_portions import PortionCalculatorScreen
        app, db = make_app(size)
        ids = sample_recipes(db)
        app.show(PortionCalculatorScreen, ids[key])
        pump(app)
        return app, db, ids, app.current

    def answer_text(self, calc):
        return [w.cget("text") for w in calc.answer.winfo_children()]

    def test_each_mode_answer(self):
        app, db, ids, calc = self.open()
        try:
            self.assertIn("Each", calc.mode_var.get())
            self.assertEqual(calc.mode_box.winfo_children()[0].cget("text"),
                             portions.MODE_HINTS[portions.EACH])
            self.assertTrue(str(calc.pdf_btn.cget("state")) == "disabled"
                            or calc.pdf_btn.instate(["disabled"]))
            calc.guests_var.set("120")
            pump(app, 3)
            text = self.answer_text(calc)
            self.assertEqual(text[:2], ["You need 120 pieces.", "Make 3 batches."])
            self.assertIn("Food cost: $120.00 for 120 guests", text)
            self.assertIn("($1.00 per guest)", text)
            self.assertFalse(calc.pdf_btn.instate(["disabled"]))
            self.assertIn("One batch makes 40 portions", calc.recipe_hint.cget("text"))
        finally:
            app.destroy()

    def test_pan_mode_defaults_and_answer(self):
        app, db, ids, calc = self.open("lasagna")
        try:
            calc.guests_var.set("120")
            calc.mode_var.set(portions.MODE_LABELS[portions.PAN])
            pump(app, 3)
            self.assertEqual(calc.pan_var.get(), "Full medium (12 x 20 x 4)")
            self.assertEqual(calc.cuts_var.get(), "24")
            calc.served_var.set("6")
            calc.served_unit.set("oz")
            pump(app, 3)
            text = self.answer_text(calc)
            self.assertEqual(text[:2], ["You need 5 full pans.", "Make 3 batches."])
            calc.pan_var.set("Half medium (12 x 10 x 4)")
            pump(app, 3)
            self.assertEqual(calc.cuts_var.get(), "12")
            calc.pan_var.set(next(l for l in calc.pan_labels if l.startswith("Third, medium")
                                  or l.startswith("Third medium")))
            self.assertEqual(calc.cuts_var.get(), "8")
            calc.pan_var.set(next(l for l in calc.pan_labels if l.startswith("Fourth")))
            pump(app, 3)
            self.assertEqual(calc.cuts_var.get(), "")       # other pans: the cook types it
            self.assertIn("cuts per pan", self.answer_text(calc)[0])
            calc.cuts_var.set("10")
            pump(app, 3)
            self.assertEqual(self.answer_text(calc)[0], "You need 12 fourth pans.")
        finally:
            app.destroy()

    def test_scoop_mode_answer_and_fit(self):
        app, db, ids, calc = self.open("mash")
        try:
            calc.guests_var.set("120")
            calc.mode_var.set(portions.MODE_LABELS[portions.SCOOP])
            pump(app, 3)
            calc.pan_var.set("Half medium (12 x 10 x 4)")
            calc.scoop_var.set("#8 scoop = 4 fl oz")
            calc.served_var.set("6")
            calc.served_unit.set("oz")
            calc.net_var.set("10")
            calc.net_unit.set("lb")
            pump(app, 3)
            text = self.answer_text(calc)
            self.assertEqual(text[:3], ["Each half pan gives 26 portions.",
                                        "You need 5 half pans.", "Make 3 batches."])
            self.assertTrue(any("6.0 qt without spilling" in t for t in text))
            self.assertEqual(calc.pan_hint.cget("text"),
                             "Holds 6.0 qt without spilling (Book of Yields 8e).")
        finally:
            app.destroy()

    def test_show_me_the_math_toggles(self):
        app, db, ids, calc = self.open()
        try:
            calc.guests_var.set("120")
            pump(app, 3)
            self.assertFalse(calc.math_box.winfo_ismapped())
            calc.math_btn.invoke()
            pump(app, 3)
            self.assertTrue(calc.math_box.winfo_ismapped())
            self.assertEqual(calc.math_btn.cget("text"), "Hide the Math \u25be")
            texts = [w.cget("text") for w in calc.math_box.winfo_children()]
            self.assertIn("Step 1. Pieces.", texts)
            self.assertTrue(any(t.startswith("Step") and "Food cost" in t for t in texts))
            calc.math_btn.invoke()
            pump(app, 3)
            self.assertFalse(calc.math_box.winfo_ismapped())
        finally:
            app.destroy()

    def test_jump_buttons(self):
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        app, db, ids, calc = self.open("lasagna")
        try:
            calc.recipe_btn.invoke()
            pump(app)
            self.assertIsInstance(app.current, DishScreen)
            self.assertEqual((app.current.rid, app.current.view), (ids["lasagna"], "recipe"))
            from brigadeos.ui_portions import PortionCalculatorScreen
            app.show(PortionCalculatorScreen, ids["lasagna"])
            pump(app)
            app.current.cost_btn.invoke()
            pump(app)
            self.assertEqual((app.current.rid, app.current.view), (ids["lasagna"], "cost"))
            app.show(PortionCalculatorScreen, ids["lasagna"])
            pump(app)
            app.current.back()
            pump(app)
            self.assertIsInstance(app.current, RecipeListScreen)
            self.assertEqual(app.current.view, "recipe")
        finally:
            app.destroy()

    def test_pdf_reuses_the_scale_recipe_pdf_and_leaves_recipe_alone(self):
        from unittest import mock
        from brigadeos import pdf
        app, db, ids, calc = self.open("lasagna")
        try:
            calc.guests_var.set("120")
            calc.mode_var.set(portions.MODE_LABELS[portions.PAN])
            calc.served_var.set("6")
            calc.served_unit.set("oz")
            pump(app, 3)
            before = dict(db.get_recipe(ids["lasagna"]))
            path = os.path.join(tempfile.mkdtemp(), "plan.pdf")
            with mock.patch.object(pdf, "recipe_pdf", wraps=pdf.recipe_pdf) as spy:
                calc.write_pdf(path)
            self.assertEqual(spy.call_count, 1)
            args, kw = spy.call_args
            self.assertEqual(args[1], ids["lasagna"])
            self.assertAlmostEqual(args[4], 3.0)                  # the batch factor
            self.assertIn("You need 5 full pans.", kw["plan"])
            self.assertTrue(kw["plan"][0].startswith("Made "))
            data = open(path, "rb").read()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertIn(b"PORTION PLAN", data)
            self.assertEqual(before, dict(db.get_recipe(ids["lasagna"])))
            self.assertRegex(calc.default_name(),
                             r"^Sample Lasagna batch - Portion Plan 120 guests \d{4}-\d{2}-\d{2}\.pdf$")
        finally:
            app.destroy()

    def test_fits_1024x768_scoop_mode_with_math_open(self):
        app, db, ids, calc = self.open("mash")
        try:
            calc.guests_var.set("120")
            calc.mode_var.set(portions.MODE_LABELS[portions.SCOOP])
            calc.served_var.set("6")
            calc.net_var.set("10")
            calc.math_btn.invoke()
            pump(app, 6)
            # the Save PDF / Print bar is always on screen
            self.assertLessEqual(calc.pdf_btn.winfo_rooty() + calc.pdf_btn.winfo_height(),
                                 app.winfo_rooty() + app.winfo_height())
            self.assertTrue(calc.pdf_btn.winfo_ismapped())
        finally:
            app.destroy()


class ScalePdfUnchanged(unittest.TestCase):
    def test_recipe_pdf_without_plan_has_no_plan_block(self):
        from brigadeos import pdf
        from brigadeos.db import Database
        db = Database(":memory:")
        db.set_currency("$")
        ids = sample_recipes(db)
        path = os.path.join(tempfile.mkdtemp(), "r.pdf")
        pdf.recipe_pdf(db, ids["lasagna"], path, "U.S.", 2.0)
        data = open(path, "rb").read()
        self.assertNotIn(b"PORTION PLAN", data)
        self.assertIn(b"Scaled copy", data)


if __name__ == "__main__":
    unittest.main()
