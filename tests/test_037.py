# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.7-beta: Korean won, Baker's Percentage weights-first, arrow keys everywhere, sharp small
icons, bar pack sizes, a simple SDS link and the SDS List PDF, Title Case buttons, mL."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import costing, pdf, rules  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import dialogs, make_app, texts  # noqa: E402
from test_032 import gui  # noqa: E402


def _trees(w):
    out = [w] if w.winfo_class() == "Treeview" else []
    for c in w.winfo_children():
        out += _trees(c)
    return out


def won_db():
    db = Database(":memory:")
    db.set_currency("₩")
    return db


class WonFormat(unittest.TestCase):
    def test_whole_won_commas_no_decimals(self):
        f = rules.format_money
        self.assertEqual(f(1395, "₩"), "₩1,395")
        self.assertEqual(f(9575, "₩"), "₩9,575")
        self.assertEqual(f(10000, "₩"), "₩10,000")
        self.assertEqual(f(0, "₩"), "₩0")
        self.assertEqual(f(1234567, "₩"), "₩1,234,567")

    def test_always_rounds_up_to_the_next_whole_won(self):
        f = rules.format_money
        self.assertEqual(f(1394.2, "₩"), "₩1,395")
        self.assertEqual(f(1394.0001, "₩"), "₩1,395")
        self.assertEqual(f(0.3, "₩"), "₩1")
        self.assertEqual(f(0.0044, "₩", small=True), "₩1")      # never 4 decimals in won
        # float dust from the math does not push a whole number up
        self.assertEqual(f(0.1 * 3 * 1000 + 0.0000000001, "₩"), "₩300")
        self.assertEqual(f(13950 / 10, "₩"), "₩1,395")
        self.assertEqual(f(-5.2, "₩"), "-₩6")                     # a loss is not shown smaller

    def test_dollars_unchanged(self):
        f = rules.format_money
        self.assertEqual(f(1394.2, "$"), "$1,394.20")
        self.assertEqual(f(0.0044, "$", small=True), "$0.0044")
        self.assertEqual(f(None, "₩"), "")

    def test_won_is_in_the_currency_list_and_dollar_stays_first(self):
        self.assertEqual(rules.CURRENCIES[0], "$")
        self.assertIn("₩", rules.CURRENCIES)
        self.assertIn("KRW", rules.CURRENCY_NAMES["₩"])
        db = won_db()
        self.assertEqual(db.currency(), "₩")

    def test_full_precision_is_kept_in_the_file(self):
        db = won_db()
        i = db.add_item(dict(area="Dry", description="Salt", unit="kg", price=1394.2,
                             purchase_weight=1, weight_unit="kg"))
        self.assertAlmostEqual(db.get_item(i)["price"], 1394.2)
        r = db.add_recipe("Pinch", portions=1)
        db.add_costed_line(r, i, 1, "g")
        card = costing.cost_card(db, r)
        self.assertAlmostEqual(card["food_total"], 1.3942)       # not rounded in the math
        self.assertEqual(rules.format_money(card["food_total"], "₩"), "₩2")

    def test_form_box_shows_whole_won_without_cents(self):
        from brigadeos.ui_common import money_text
        self.assertEqual(money_text(9575, "₩"), "9575")
        self.assertEqual(money_text(1394.2, "₩"), "1394.2")       # kept exactly, never rounded
        self.assertEqual(money_text(45, "$"), "45.00")

    def test_pour_text_in_won(self):
        db = won_db()
        i = db.add_item(dict(area="Bar", description="Soju", unit="btl", price=1500,
                             purchase_weight=360, weight_unit="ml", pour_size=50,
                             pour_unit="ml"))
        txt = costing.pour_text(db, db.get_item(i))
        self.assertTrue(txt.startswith("₩209/pour"), txt)        # 1500/360*50 = 208.33 -> 209


class WonPDF(unittest.TestCase):
    def test_cost_card_pdf_draws_the_won_sign(self):
        db = won_db()
        i = db.add_item(dict(area="Cold", description="Pork belly", unit="kg", price=18950,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Samgyeopsal", portions=4, menu_price=15000)
        db.add_costed_line(r, i, 1.2, "kg")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "c.pdf")
            pdf.cost_card_pdf(db, r, path)
            data = open(path, "rb").read()
        self.assertIn(pdf.WON_TJ, data)                    # W with = over it, never a '?'
        self.assertIn(b"22,740", data)                     # 18,950 x 1.2 = 22,740
        self.assertNotIn(b"?22", data)
        self.assertNotIn(b"22,740.00", data)

    def test_plain_text_still_uses_tj(self):
        self.assertEqual(pdf._show("Food total"), b"(Food total) Tj")
        self.assertTrue(pdf._show("₩1,395").endswith(b"] TJ"))


@gui
class WonScreens(unittest.TestCase):
    def test_settings_can_switch_to_won_and_shows_the_name(self):
        from brigadeos.ui_settings import SettingsScreen
        app, _db = make_app()
        try:
            app.show(SettingsScreen)
            app.update()
            scr = app.current
            scr.cur_var.set("₩")
            scr.change_currency()
            app.update()
            self.assertEqual(app.db.currency(), "₩")
            self.assertIn("KRW", scr.cur_name.cget("text"))
            self.assertIn("₩1,395", scr.cur_name.cget("text"))
            self.assertEqual(app.money(1394.2), "₩1,395")
        finally:
            app.destroy()

    def test_cost_card_screen_in_won(self):
        from brigadeos.ui_recipes import RecipeListScreen
        app, _db = make_app()
        try:
            app.db.set_currency("₩")
            i = app.db.add_item(dict(area="Cold", description="Pork belly", unit="kg",
                                     price=18950, purchase_weight=1, weight_unit="kg"))
            r = app.db.add_recipe("Samgyeopsal", portions=4, menu_price=15000)
            app.db.add_costed_line(r, i, 1.2, "kg")
            from brigadeos.ui_recipes import DishScreen
            app.show(DishScreen, r, "cost")
            app.update()
            shown = " ".join(texts(app.current))
            self.assertIn("₩22,740", shown)                       # food total
            self.assertIn("₩10,000/kg at 80% = ₩12,500/kg", shown)
            rows = []
            for tree in _trees(app.current):
                for iid in tree.get_children():
                    rows.append(" ".join(str(x) for x in tree.item(iid, "values")))
            self.assertTrue(any("₩18,950/kg" in r_ and "₩22,740" in r_ for r_ in rows), rows)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
