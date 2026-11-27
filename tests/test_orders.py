# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Step 3: Inventory Count and Order Sheet."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import orders, pdf, rules
from brigadeos.db import Database


def add(db, **kw):
    d = dict(area="Dry", description="Item", on_hand=0, unit="case")
    d.update(kw)
    return db.add_item(d)


class OrderQuantity(unittest.TestCase):
    def item(self, par, on_hand, **kw):
        db = Database(":memory:")
        return db.get_item(add(db, par=par, on_hand=on_hand, **kw))

    def test_spec_example_par_4_have_1_order_3(self):
        self.assertEqual(rules.order_quantity_whole(self.item(4, 1)), 3)

    def test_at_or_above_par_is_zero_never_negative(self):
        self.assertEqual(rules.order_quantity_whole(self.item(4, 4)), 0)
        self.assertEqual(rules.order_quantity_whole(self.item(4, 9)), 0)

    def test_rounds_up_to_whole_units(self):
        # 4 - 1.5 = 2.5 -> 3 cases;  2.5 - 2.2 = 0.3 -> 1;  3 - 0.4 = 2.6 -> 3
        self.assertEqual(rules.order_quantity_whole(self.item(4, 1.5)), 3)
        self.assertEqual(rules.order_quantity_whole(self.item(2.5, 2.2)), 1)
        self.assertEqual(rules.order_quantity_whole(self.item(3, 0.4, unit="gal")), 3)

    def test_exact_whole_amount_does_not_round_up_by_float_noise(self):
        self.assertEqual(rules.order_quantity_whole(self.item(1.1, 0.1)), 1)   # 1.0000000000000002
        self.assertEqual(rules.order_quantity_whole(self.item(0.3, 0.0)), 1)

    def test_blank_par_is_none_not_zero(self):
        self.assertIsNone(rules.order_quantity_whole(self.item(None, 0)))

    def test_par_zero_means_nothing_to_order(self):
        self.assertEqual(rules.order_quantity_whole(self.item(0, 0)), 0)


class Grouping(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        add(self.db, description="Tomatoes", vendor="Sysco", par=4, on_hand=1)
        add(self.db, description="Flour", vendor="sysco ", par=2, on_hand=0)
        add(self.db, description="Cream", vendor="Valley Dairy", par=6, on_hand=2, unit="qt",
            area="Cold")
        add(self.db, description="Butter", vendor="Anchor Foods", par=3, on_hand=1.5, area="Cold")
        add(self.db, description="Parchment", par=3, on_hand=1.5)               # no vendor
        add(self.db, description="Foil", vendor="  ", par=1, on_hand=0)         # blank vendor

    def test_vendors_a_to_z_no_vendor_last(self):
        names = [v for v, _ in orders.order_lines(self.db)]
        self.assertEqual(names, ["Anchor Foods", "Sysco", "Valley Dairy", "No vendor entered"])

    def test_same_vendor_in_different_case_is_one_group_and_lines_a_to_z(self):
        groups = dict(orders.order_lines(self.db))
        self.assertEqual([l["description"] for l in groups["Sysco"]], ["Flour", "Tomatoes"])

    def test_no_vendor_items_listed_at_end(self):
        groups = orders.order_lines(self.db)
        last_vendor, lines = groups[-1]
        self.assertEqual(last_vendor, "No vendor entered")
        self.assertEqual([l["description"] for l in lines], ["Foil", "Parchment"])

    def test_line_carries_par_unit_and_rounded_quantity(self):
        groups = dict(orders.order_lines(self.db))
        butter = groups["Anchor Foods"][0]
        self.assertEqual((butter["par"], butter["unit"], butter["qty"]), (3.0, "case", 2))  # 1.5 -> 2
        cream = groups["Valley Dairy"][0]
        self.assertEqual((cream["par"], cream["unit"], cream["qty"]), (6.0, "qt", 4))


class Exclusions(unittest.TestCase):
    def test_only_purchased_items_with_par_below_par(self):
        db = Database(":memory:")
        add(db, description="Below", par=4, on_hand=1, vendor="V")
        add(db, description="At par", par=4, on_hand=4, vendor="V")
        add(db, description="Above par", par=4, on_hand=7, vendor="V")
        add(db, description="No par", par=None, on_hand=0, vendor="V")
        add(db, description="House ranch", area="House-Made", unit="L", par=9, on_hand=0)
        add(db, description="Bar lime", area="Bar", par=3, on_hand=1, vendor="V")
        add(db, description="Sanitizer", area="Chemical", par=2, on_hand=0, vendor="V")
        lines = [l["description"] for _, ls in orders.order_lines(db) for l in ls]
        self.assertEqual(sorted(lines), ["Bar lime", "Below", "Sanitizer"])

    def test_nothing_to_order_gives_empty_list(self):
        db = Database(":memory:")
        add(db, par=2, on_hand=5)
        self.assertEqual(orders.order_lines(db), [])


class CountSheet(unittest.TestCase):
    def test_areas_in_spec_order_and_low_flag(self):
        db = Database(":memory:")
        add(db, description="Ice", area="Freezer", par=2, on_hand=1)
        add(db, description="Rub", area="House-Made", unit="kg", par=5)
        add(db, description="Flour", par=2, on_hand=3)
        add(db, description="NoPar", par=None, on_hand=0)
        sheet = orders.count_sheet(db)
        self.assertEqual([a for a, _ in sheet], rules.AREAS)
        by = {a: rows for a, rows in sheet}
        self.assertTrue(by["Freezer"][0]["low"])
        self.assertEqual(by["Freezer"][0]["order_qty"], 1)
        self.assertFalse(by["Dry"][0]["low"] and by["Dry"][1]["low"])
        self.assertFalse([r for r in by["Dry"] if r["description"] == "NoPar"][0]["low"])
        self.assertIsNone(by["House-Made"][0]["par"])       # House-Made has no par
        self.assertFalse(by["House-Made"][0]["low"])

    def test_typing_on_hand_updates_the_item_and_the_flag(self):
        db = Database(":memory:")
        i = add(db, par=4, on_hand=1)
        self.assertTrue(rules.is_low(db.get_item(i)))
        db.set_on_hand(i, "5")
        self.assertEqual(db.get_item(i)["on_hand"], 5.0)
        self.assertFalse(rules.is_low(db.get_item(i)))
        db.set_on_hand(i, "3.5")
        self.assertTrue(rules.is_low(db.get_item(i)))

    def test_bad_counts_are_refused_and_nothing_changes(self):
        db = Database(":memory:")
        i = add(db, par=4, on_hand=2)
        for bad in ("", "  ", "abc", "-1", "nan", "inf"):
            with self.assertRaises(ValueError):
                db.set_on_hand(i, bad)
        self.assertEqual(db.get_item(i)["on_hand"], 2.0)
        db.set_on_hand(i, "0")                      # zero is a real count
        self.assertEqual(db.get_item(i)["on_hand"], 0.0)

    def test_count_survives_reopen(self):
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        db = Database(path)
        i = add(db, par=4, on_hand=1)
        db.set_on_hand(i, "2.5")
        db.close()
        self.assertEqual(Database(path).get_item(i)["on_hand"], 2.5)


def read(path):
    with open(path, "rb") as f:
        return f.read()


class Pdfs(unittest.TestCase):
    def kitchen(self):
        db = Database(":memory:")
        db.set_currency_once("$")
        db.set_restaurant_name("Test Kitchen")
        add(db, description="Tomatoes", vendor="Sysco", par=4, on_hand=1)
        add(db, description="Ranch", area="House-Made", unit="L", on_hand=1)
        return db

    def test_order_sheet_pdf_uses_saved_page_size_and_name(self):
        db = self.kitchen()
        d = tempfile.mkdtemp()
        a4 = os.path.join(d, "a.pdf")
        pdf.order_sheet_pdf(db, a4)
        data = read(a4)
        self.assertIn(b"MediaBox [0 0 595.28 841.89]", data)
        self.assertIn(b"Test Kitchen", data)
        self.assertIn(b"Tomatoes", data)
        self.assertNotIn(b"Ranch", data)                 # House-Made left off
        db.set_page_size("Letter")
        lt = os.path.join(d, "l.pdf")
        pdf.order_sheet_pdf(db, lt)
        self.assertIn(b"MediaBox [0 0 612.00 792.00]", read(lt))

    def test_count_sheet_pdf_has_a_page_per_area_with_items_and_uses_letter(self):
        db = self.kitchen()
        db.set_page_size("Letter")
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        pdf.count_sheet_pdf(db, path)
        data = read(path)
        self.assertEqual(data.count(b"/Type /Page "), 2)   # Dry and House-Made
        self.assertIn(b"MediaBox [0 0 612.00 792.00]", data)
        self.assertIn(b"Order 3", data)
        self.assertIn(b"Tomatoes  LOW", data)

    def test_empty_order_sheet_says_nothing_to_order(self):
        db = Database(":memory:")
        path = os.path.join(tempfile.mkdtemp(), "o.pdf")
        pdf.order_sheet_pdf(db, path)
        self.assertIn(b"Nothing to order", read(path))

    def test_long_list_runs_onto_a_second_page(self):
        db = Database(":memory:")
        for n in range(80):
            add(db, description=f"Item {n:02d}", vendor="V", par=4, on_hand=0)
        path = os.path.join(tempfile.mkdtemp(), "o.pdf")
        pdf.order_sheet_pdf(db, path)
        self.assertGreaterEqual(read(path).count(b"/Type /Page "), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
