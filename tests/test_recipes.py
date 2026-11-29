# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Step 2: one dish record with two views, costing, units, scaling, House-Made links."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import costing, units
from brigadeos.db import Database


def kitchen():
    db = Database(":memory:")
    db.set_currency("$")
    ids = {}
    ids["lettuce"] = db.add_item(dict(area="Cold", description="Romaine", on_hand=5, unit="case",
                                      price=24.0, purchase_weight=10, weight_unit="kg",
                                      yield_pct=75))
    ids["buttermilk"] = db.add_item(dict(area="Cold", description="Buttermilk", on_hand=2,
                                         unit="L", price=4.0, yield_pct=100))
    ids["mayo"] = db.add_item(dict(area="Dry", description="Mayonnaise", on_hand=1, unit="L",
                                   price=4.0, yield_pct=100))
    ids["eggs"] = db.add_item(dict(area="Cold", description="Eggs", on_hand=2, unit="case",
                                   pack_count=180, price=54.0))
    return db, ids


def ranch_recipe(db, ids):
    """Ranch batch costing exactly $15 and yielding 5 L, linked to a House-Made item."""
    r = db.add_recipe("House ranch", yield_amount=5, yield_unit="L")
    db.add_costed_line(r, ids["buttermilk"], 2, "L")      # 2 L x $4.00/L = $8.00
    db.add_costed_line(r, ids["mayo"], 1.75, "L")         # 1.75 L x $4.00/L = $7.00
    db.add_text_line(r, "salt and pepper to taste")
    item = db.add_item(dict(area="House-Made", description="Ranch dressing", on_hand=0,
                            unit="L", recipe_id=r, allergen=True))
    return r, item


class SharedRecord(unittest.TestCase):
    def test_cost_card_line_shows_in_recipe_and_edits_sync_both_ways(self):
        db, ids = kitchen()
        r = db.add_recipe("Salad")
        lid = db.add_costed_line(r, ids["lettuce"], 200, "g")       # added on the Cost Card
        recipe_view = [l for l in db.list_lines(r)]                  # Recipe view reads all lines
        self.assertEqual([(l["id"], l["amount"], l["unit"]) for l in recipe_view],
                         [(lid, 200.0, "g")])
        db.update_line(lid, amount=250)                              # edited on the Recipe view
        card = costing.cost_card(db, r)
        self.assertEqual(card["lines"][0]["amount"], 250.0)
        db.update_line(lid, amount=300, unit="g")                    # edited on the Cost Card
        self.assertEqual(db.list_lines(r)[0]["amount"], 300.0)

    def test_uncosted_lines_show_on_the_cost_card_at_zero_and_are_not_added_to_food_total(self):
        db, ids = kitchen()
        r = db.add_recipe("Salad")
        db.add_costed_line(r, ids["lettuce"], 1, "kg")
        before = costing.cost_card(db, r)["food_total"]
        db.add_text_line(r, "Water", 450, "g")
        db.add_text_line(r, "salt and pepper to taste")
        card = costing.cost_card(db, r)
        self.assertEqual(card["food_total"], before)
        self.assertEqual(len(card["lines"]), 3)
        water, salt = card["lines"][1], card["lines"][2]
        self.assertEqual((water["name"], water["amount"], water["unit"], water["total"]),
                         ("Water", 450.0, "g", 0.0))
        self.assertEqual(water["note"], "covered by Q-factor")
        self.assertFalse(water["costed"])
        self.assertEqual((salt["name"], salt["amount"], salt["total"]),
                         ("salt and pepper to taste", None, 0.0))
        self.assertEqual(len(db.list_lines(r)), 3)
        self.assertEqual(len(db.list_lines(r, "text")), 2)

    def test_saved_to_disk_and_reloaded(self):
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        db = Database(path)
        db.set_currency("$")
        i = db.add_item(dict(area="Dry", description="Rice", unit="kg", price=2,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Rice", station="Sauté", notes="Rinse well", q_factor_pct=10)
        db.add_costed_line(r, i, 500, "g")
        db.add_step(r, "Boil", 100, "°C", 18, "minutes")
        db.close()
        db = Database(path)
        rec = db.get_recipe(r)
        self.assertEqual((rec["station"], rec["notes"], rec["q_factor_pct"]),
                         ("Sauté", "Rinse well", 10.0))
        self.assertEqual(db.list_steps(r)[0]["temp"], 100.0)
        self.assertAlmostEqual(costing.cost_card(db, r)["food_total"], 1.0)


class CostMath(unittest.TestCase):
    def test_spec_example_q_factor_cogs_gross_profit(self):
        # Food total $4.00, Q 8%, COGS 32% -> 0.32, 4.32, 13.50, 9.18 (spec section 8)
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="X", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Plate")
        db.add_costed_line(r, i, 1, "kg")
        c = costing.cost_card(db, r)
        self.assertAlmostEqual(c["food_total"], 4.00)
        self.assertAlmostEqual(c["q_money"], 0.32)
        self.assertAlmostEqual(c["portion_cost"], 4.32)
        self.assertAlmostEqual(c["selling_price"], 13.50)
        self.assertAlmostEqual(c["gross_profit"], 9.18)
        self.assertIsNone(c["menu_price"])
        self.assertIsNone(c["actual_food_cost_pct"])
        self.assertIsNone(c["actual_gross_profit"])

    def test_yield_raises_ep_cost(self):
        # Onions $3.00/kg AP at 80% yield -> $3.75/kg EP; 400 g costs 0.4 x 3.75 = $1.50
        db = Database(":memory:")
        i = db.add_item(dict(area="Cold", description="Onion", unit="kg", price=3,
                             purchase_weight=1, weight_unit="kg", yield_pct=80))
        r = db.add_recipe("Soup")
        db.add_costed_line(r, i, 400, "g")
        line = costing.cost_card(db, r)["lines"][0]
        self.assertAlmostEqual(line["unit_cost"] * 1000, 3.75)
        self.assertAlmostEqual(line["total"], 1.50)

    def test_case_with_pack_count_costs_by_the_each(self):
        db, ids = kitchen()
        r = db.add_recipe("Eggs")
        db.add_costed_line(r, ids["eggs"], 2, "dozen")   # $54 / 180 = $0.30 each x 24
        self.assertAlmostEqual(costing.cost_card(db, r)["food_total"], 7.20)

    def test_portions_divide_the_total(self):
        db, ids = kitchen()
        r = db.add_recipe("Salad", portions=4)
        db.add_costed_line(r, ids["lettuce"], 1, "kg")   # $2.40/kg AP / 0.75 = $3.20
        c = costing.cost_card(db, r)
        self.assertAlmostEqual(c["food_total"], 3.20)
        self.assertAlmostEqual(c["portion_cost"], 3.20 * 1.08 / 4)

    def test_wrong_kind_of_unit_is_not_costed(self):
        db, ids = kitchen()
        r = db.add_recipe("Bad")
        db.add_costed_line(r, ids["lettuce"], 1, "L")    # lettuce is bought by weight
        c = costing.cost_card(db, r)
        self.assertEqual(c["food_total"], 0)
        self.assertTrue(c["errors"])

    def test_price_change_flows_through(self):
        db, ids = kitchen()
        r = db.add_recipe("Salad")
        db.add_costed_line(r, ids["lettuce"], 1, "kg")
        item = db.get_item(ids["lettuce"])
        item["price"] = 48.0
        db.update_item(ids["lettuce"], item)
        self.assertAlmostEqual(costing.cost_card(db, r)["food_total"], 6.40)


class Units(unittest.TestCase):
    def test_exact_conversions(self):
        self.assertAlmostEqual(units.convert(1, "lb", "g"), 453.59237)
        self.assertAlmostEqual(units.convert(16, "oz", "lb"), 1.0)
        self.assertAlmostEqual(units.convert(1, "gal", "qt"), 4.0)
        self.assertAlmostEqual(units.convert(1, "qt", "fl oz"), 32.0)
        self.assertAlmostEqual(units.convert(1, "gal", "L"), 3.785411784)
        self.assertAlmostEqual(units.convert(250, "mL", "L"), 0.25)
        self.assertAlmostEqual(units.convert(2, "dozen", "each"), 24)
        with self.assertRaises(units.UnitError):
            units.convert(1, "kg", "L")

    def test_display_only_conversion(self):
        self.assertEqual(units.display(1500, "g", "Metric"), (1.5, "kg"))
        v, u = units.display(1, "kg", "U.S.")
        self.assertEqual(u, "lb")
        self.assertAlmostEqual(v, 2.20462262, places=6)
        v, u = units.display(250, "mL", "U.S.")
        self.assertEqual(u, "fl oz")
        self.assertAlmostEqual(v, 8.4535058, places=5)
        self.assertEqual(units.display(4, "qt", "U.S."), (1.0, "gal"))
        self.assertEqual(units.display(3, "each", "U.S."), (3, "each"))

    def test_switching_display_does_not_change_stored_numbers(self):
        db, ids = kitchen()
        r = db.add_recipe("Salad")
        lid = db.add_costed_line(r, ids["lettuce"], 200, "g")
        units.display(200, "g", "U.S.")
        self.assertEqual(db.get_line(lid)["amount"], 200.0)

    def test_temperatures(self):
        self.assertEqual(units.both_temps(175, "°C"), "175°C / 347°F")
        self.assertEqual(units.both_temps(350, "°F"), "350°F / 177°C")
        self.assertAlmostEqual(units.c_to_f(100), 212)


class Scaling(unittest.TestCase):
    def test_factor_from_main_item_spec_example(self):
        db = Database(":memory:")
        pork = db.add_item(dict(area="Cold", description="Pork", unit="kg", price=8,
                                purchase_weight=1, weight_unit="kg"))
        salt = db.add_item(dict(area="Dry", description="Salt", unit="kg", price=1,
                                purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Sausage", portions=10)
        main = db.add_costed_line(r, pork, 1000, "g")
        db.add_costed_line(r, salt, 200, "g")
        db.set_main_line(r, main)
        k = costing.scale_factor_by_main(db, r, 4, "kg")       # 4000 g / 1000 g
        self.assertAlmostEqual(k, 4)
        card = costing.cost_card(db, r, k)
        self.assertAlmostEqual(card["lines"][1]["amount"], 800)  # 200 g x 4
        self.assertAlmostEqual(card["portions"], 40)
        self.assertAlmostEqual(card["food_total"], 4 * (8 + 0.2))
        # original record unchanged
        self.assertEqual(db.get_line(main)["amount"], 1000)
        self.assertAlmostEqual(costing.scale_factor_by_main(db, r, 2.2046226218, "lb"), 1, 6)

    def test_needs_main_item(self):
        db, ids = kitchen()
        r = db.add_recipe("X")
        with self.assertRaises(costing.CostError):
            costing.scale_factor_by_main(db, r, 1, "kg")


class HouseMade(unittest.TestCase):
    def test_ranch_cost_comes_from_linked_recipe(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        self.assertAlmostEqual(costing.food_total(db, r), 15.00)
        c, basis, linked = costing.effective_house_cost(db, db.get_item(ranch))
        self.assertTrue(linked)
        self.assertEqual(basis, "L")
        self.assertAlmostEqual(c, 3.00)                         # 15 / 5 L
        salad = db.add_recipe("Wedge salad")
        db.add_costed_line(salad, ranch, 250, "mL")
        self.assertAlmostEqual(costing.cost_card(db, salad)["food_total"], 0.75)

    def test_ingredient_price_change_flows_through_house_made(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        salad = db.add_recipe("Wedge salad")
        db.add_costed_line(salad, ranch, 250, "mL")
        bm = db.get_item(ids["buttermilk"])
        bm["price"] = 6.5                                       # 2 L x 6.50 = 13 -> batch $20
        db.update_item(ids["buttermilk"], bm)
        self.assertAlmostEqual(costing.effective_house_cost(db, db.get_item(ranch))[0], 4.00)
        self.assertAlmostEqual(costing.cost_card(db, salad)["food_total"], 1.00)

    def test_link_replaces_hand_typed_cost(self):
        db, ids = kitchen()
        r, _ = ranch_recipe(db, ids)
        i = db.add_item(dict(area="House-Made", description="Old ranch", unit="L",
                             cost_per=9.99, cost_basis="L"))
        self.assertAlmostEqual(costing.effective_house_cost(db, db.get_item(i))[0], 9.99)
        item = db.get_item(i)
        item["recipe_id"] = r
        db.update_item(i, item)
        self.assertAlmostEqual(costing.effective_house_cost(db, db.get_item(i))[0], 3.00)

    def test_deleting_recipe_unlinks(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        db.delete_recipe(r)
        self.assertIsNone(db.get_item(ranch)["recipe_id"])

    def test_dish_cannot_use_its_own_house_made_item(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        with self.assertRaises(ValueError):
            db.add_costed_line(r, ranch, 100, "mL")

    def test_loop_through_two_recipes_is_caught(self):
        db, ids = kitchen()
        a, item_a = ranch_recipe(db, ids)
        b = db.add_recipe("B", yield_amount=1, yield_unit="L")
        item_b = db.add_item(dict(area="House-Made", description="B item", unit="L", recipe_id=b))
        db.add_costed_line(b, item_a, 100, "mL")
        db.add_costed_line(a, item_b, 100, "mL")              # a -> b -> a
        with self.assertRaises(costing.CostError):
            costing.food_total(db, a)

    def test_used_item_cannot_be_deleted(self):
        db, ids = kitchen()
        ranch_recipe(db, ids)
        with self.assertRaises(ValueError):
            db.delete_item(ids["buttermilk"])


class Allergens(unittest.TestCase):
    def test_flag_carries_from_house_made_to_both_views(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        salad = db.add_recipe("Wedge salad")
        db.add_costed_line(salad, ids["lettuce"], 150, "g")
        self.assertEqual(costing.cost_card(db, salad)["allergens"], [])
        db.add_costed_line(salad, ranch, 60, "mL")
        self.assertEqual(costing.cost_card(db, salad)["allergens"], ["Ranch dressing"])

    def test_unchecked_box_adds_no_flag(self):
        db, ids = kitchen()
        rub = db.add_item(dict(area="House-Made", description="Rub", unit="kg", cost_per=10,
                               cost_basis="kg", allergen=False))
        r = db.add_recipe("Ribs")
        db.add_costed_line(r, rub, 30, "g")
        self.assertEqual(costing.cost_card(db, r)["allergens"], [])

    def test_flag_carries_through_a_house_made_used_inside_another(self):
        db, ids = kitchen()
        r, ranch = ranch_recipe(db, ids)
        dip = db.add_recipe("Buffalo dip", yield_amount=2, yield_unit="L")
        db.add_costed_line(dip, ranch, 500, "mL")
        dip_item = db.add_item(dict(area="House-Made", description="Buffalo dip", unit="L",
                                    recipe_id=dip, allergen=False))
        wings = db.add_recipe("Wings")
        db.add_costed_line(wings, dip_item, 60, "mL")
        self.assertEqual(costing.cost_card(db, wings)["allergens"], ["Ranch dressing"])


class Pdfs(unittest.TestCase):
    def test_both_views_write_valid_pdfs_with_restaurant_name(self):
        from brigadeos import pdf
        db, ids = kitchen()
        db.set_restaurant_name("Test Kitchen")
        r, ranch = ranch_recipe(db, ids)
        d = tempfile.mkdtemp()
        for fn, name in ((pdf.recipe_pdf, "r.pdf"), (pdf.cost_card_pdf, "c.pdf")):
            path = os.path.join(d, name)
            fn(db, r, path)
            data = open(path, "rb").read()
            self.assertTrue(data.startswith(b"%PDF-1.4"))
            self.assertIn(b"Test Kitchen", data)
            self.assertIn(b"%%EOF", data)


class MenuPrice(unittest.TestCase):
    def test_blank_menu_price_leaves_suggested_figures_only(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="X", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Plate")
        db.add_costed_line(r, i, 1, "kg")
        c = costing.cost_card(db, r)
        self.assertIsNone(c["menu_price"])
        self.assertAlmostEqual(c["selling_price"], 13.50)
        self.assertAlmostEqual(c["gross_profit"], 9.18)

    def test_menu_price_gives_real_food_cost_percent_and_gross_profit(self):
        # Same $4.00 food / $4.32 portion cost as the spec example, menu price $9.00
        # Food cost % = 4.32 ÷ 9.00 = 48%. Gross profit at $9 = 9.00 - 4.32 = $4.68.
        # Suggested selling price at 32% COGS stays $13.50.
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="X", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Plate", menu_price=9)
        db.add_costed_line(r, i, 1, "kg")
        c = costing.cost_card(db, r)
        self.assertAlmostEqual(c["portion_cost"], 4.32)
        self.assertAlmostEqual(c["menu_price"], 9.00)
        self.assertAlmostEqual(c["actual_food_cost_pct"], 48.0)
        self.assertAlmostEqual(c["actual_gross_profit"], 4.68)
        self.assertAlmostEqual(c["selling_price"], 13.50)
        self.assertAlmostEqual(c["gross_profit"], 9.18)

    def test_clearing_menu_price_returns_to_suggested_only(self):
        db = Database(":memory:")
        i = db.add_item(dict(area="Dry", description="X", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Plate", menu_price=9)
        db.add_costed_line(r, i, 1, "kg")
        db.update_recipe(r, menu_price="")
        c = costing.cost_card(db, r)
        self.assertIsNone(c["menu_price"])
        self.assertIsNone(c["actual_food_cost_pct"])

    def test_menu_price_must_be_more_than_zero(self):
        db = Database(":memory:")
        r = db.add_recipe("Plate")
        with self.assertRaises(ValueError):
            db.update_recipe(r, menu_price=0)
        with self.assertRaises(ValueError):
            db.update_recipe(r, menu_price=-3)


class PageSize(unittest.TestCase):
    def test_default_is_a4_and_choice_is_saved(self):
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        db = Database(path)
        self.assertEqual(db.page_size(), "A4")
        db.set_page_size("Letter")
        db.close()
        again = Database(path)
        self.assertEqual(again.page_size(), "Letter")
        with self.assertRaises(ValueError):
            again.set_page_size("Legal")

    def test_pdfs_use_saved_size_and_can_override(self):
        from brigadeos import pdf
        db, ids = kitchen()
        r, _ = ranch_recipe(db, ids)
        d = tempfile.mkdtemp()
        a4 = os.path.join(d, "a4.pdf")
        letter = os.path.join(d, "letter.pdf")
        self.assertEqual(db.page_size(), "A4")
        pdf.recipe_pdf(db, r, a4)
        pdf.recipe_pdf(db, r, letter, size="Letter")
        # MediaBox [0 0 width height] in the page object
        a4_data = open(a4, "rb").read()
        letter_data = open(letter, "rb").read()
        self.assertIn(b"MediaBox [0 0 595.28 841.89]", a4_data)
        self.assertIn(b"MediaBox [0 0 612.00 792.00]", letter_data)
        db.set_page_size("Letter")
        saved = os.path.join(d, "saved.pdf")
        pdf.cost_card_pdf(db, r, saved)
        self.assertIn(b"MediaBox [0 0 612.00 792.00]", open(saved, "rb").read())

    def test_menu_price_prints_on_the_cost_card(self):
        from brigadeos import pdf
        db = Database(":memory:")
        db.set_currency("$")
        i = db.add_item(dict(area="Dry", description="X", unit="kg", price=4,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Plate", menu_price=9)
        db.add_costed_line(r, i, 1, "kg")
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        pdf.cost_card_pdf(db, r, path)
        data = open(path, "rb").read()
        self.assertIn(b"Menu Price", data)
        self.assertIn(b"$9.00", data)
        self.assertIn(b"Food Cost at Menu Price", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
