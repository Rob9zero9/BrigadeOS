# BrigadeOS - GPL-3.0-or-later. See LICENSE.
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import rules
from brigadeos.db import Database


def purchased(**kw):
    d = dict(area="Dry", description="Tomatoes #10", on_hand=1, unit="case", par=4)
    d.update(kw)
    return d


class SaveAndLoad(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "t.db")
        self.db = Database(self.path)

    def test_save_then_reload_from_file(self):
        i = self.db.add_item(purchased(vendor="Sysco", pack_count=6, price="31.50",
                                       purchase_weight=18, weight_unit="lb",
                                       yield_pct=100))
        self.db.close()
        again = Database(self.path)  # a fresh connection: really on disk
        item = again.get_item(i)
        self.assertEqual(item["description"], "Tomatoes #10")
        self.assertEqual(item["vendor"], "Sysco")
        self.assertEqual(item["price"], 31.5)
        self.assertEqual(item["par"], 4.0)
        self.assertEqual(item["unit"], "case")

    def test_edit_and_delete(self):
        i = self.db.add_item(purchased())
        self.db.update_item(i, purchased(on_hand=3, par=""))
        self.assertEqual(self.db.get_item(i)["on_hand"], 3.0)
        self.assertIsNone(self.db.get_item(i)["par"])
        self.db.delete_item(i)
        self.assertIsNone(self.db.get_item(i))

    def test_list_is_alphabetical_ignoring_case(self):
        for n in ("zucchini", "Apples", "butter"):
            self.db.add_item(purchased(description=n))
        names = [x["description"] for x in self.db.list_items()]
        self.assertEqual(names, ["Apples", "butter", "zucchini"])

    def test_list_by_area(self):
        self.db.add_item(purchased(area="Cold", description="Milk"))
        self.db.add_item(purchased(area="Dry", description="Flour"))
        self.assertEqual([x["description"] for x in self.db.list_items("Cold")], ["Milk"])

    def test_area_order_and_units_match_spec(self):
        self.assertEqual(rules.AREAS, ["Dry", "Cold", "Freezer", "House-Made", "Bar", "Chemical"])
        self.assertEqual(rules.UNITS, ["g", "kg", "oz", "lb", "mL", "L", "tsp", "tbsp", "cup",
                                       "fl oz", "pt", "qt", "gal", "each", "dozen", "case",
                                       "btl", "keg", "half keg"])  # 0.3.6 bar units

    def test_bad_input_is_refused(self):
        for bad in (purchased(description="  "), purchased(unit="bushel"),
                    purchased(area="Garage"), purchased(on_hand="abc"),
                    purchased(par=-1), purchased(yield_pct=0), purchased(yield_pct=120)):
            with self.assertRaises(ValueError):
                self.db.add_item(bad)

    def test_house_made_drops_par_and_vendor_and_keeps_allergen(self):
        i = self.db.add_item(dict(area="House-Made", description="Ranch", on_hand=2,
                                  unit="L", par=5, vendor="Sysco", price=9,
                                  cost_per="3.00", cost_basis="L", allergen=True))
        item = self.db.get_item(i)
        self.assertIsNone(item["par"])
        self.assertIsNone(item["vendor"])
        self.assertIsNone(item["price"])
        self.assertEqual(item["cost_per"], 3.0)
        self.assertEqual(item["allergen"], 1)

    def test_purchased_item_has_no_allergen(self):
        i = self.db.add_item(purchased(allergen=True))
        self.assertEqual(self.db.get_item(i)["allergen"], 0)

    def test_currency_can_be_changed_but_only_to_a_listed_symbol(self):
        self.assertIsNone(self.db.currency())
        self.db.set_currency("£")
        self.db.set_currency("$")
        self.assertEqual(self.db.currency(), "$")
        with self.assertRaises(ValueError):
            self.db.set_currency("¥")
        self.assertEqual(self.db.currency(), "$")

    def test_restaurant_name_optional(self):
        self.assertEqual(self.db.restaurant_name(), "")
        self.db.set_restaurant_name("  The Brigade  ")
        self.assertEqual(self.db.restaurant_name(), "The Brigade")


class LowParRule(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def item(self, **kw):
        return self.db.get_item(self.db.add_item(purchased(**kw)))

    def test_below_par_is_low(self):
        it = self.item(on_hand=1, par=4)
        self.assertTrue(rules.is_low(it))
        self.assertEqual(rules.order_quantity(it), 3)  # 4 - 1 = 3 cases

    def test_at_par_is_not_low(self):
        it = self.item(on_hand=4, par=4)
        self.assertFalse(rules.is_low(it))
        self.assertEqual(rules.order_quantity(it), 0)

    def test_above_par_is_not_low(self):
        it = self.item(on_hand=7, par=4)
        self.assertFalse(rules.is_low(it))
        self.assertEqual(rules.order_quantity(it), 0)

    def test_blank_par_is_never_low_and_not_zero(self):
        it = self.item(on_hand=0, par="")
        self.assertIsNone(it["par"])
        self.assertFalse(rules.is_low(it))
        self.assertIsNone(rules.order_quantity(it))

    def test_par_zero_is_a_real_par(self):
        it = self.item(on_hand=0, par=0)
        self.assertFalse(rules.is_low(it))  # 0 is not below 0

    def test_house_made_is_never_low(self):
        i = self.db.add_item(dict(area="House-Made", description="Ranch", on_hand=0,
                                  unit="L", par=10))
        it = self.db.get_item(i)
        self.assertFalse(rules.is_low(it))
        self.assertIsNone(rules.order_quantity(it))

    def test_fractional_par(self):
        it = self.item(on_hand=1.5, par=2.5, unit="kg")
        self.assertTrue(rules.is_low(it))
        self.assertEqual(rules.order_quantity(it), 1.0)


class Costing(unittest.TestCase):
    def test_onion_example_from_spec(self):
        # $3.00 per kg AP, 80% yield -> $3.75 per EP kg
        it = dict(price=3.0, purchase_weight=1.0, weight_unit="kg", yield_pct=80)
        self.assertAlmostEqual(rules.price_per_unit(it), 3.0)
        self.assertAlmostEqual(rules.ep_price_per_unit(it), 3.75)

    def test_no_weight_no_price_per_unit(self):
        self.assertIsNone(rules.price_per_unit(dict(price=5, purchase_weight=None)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
