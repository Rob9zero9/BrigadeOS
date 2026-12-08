"""Typed amounts: 4.00, 4.0, 4. and .5 are accepted everywhere a number is typed. Decimal
commas (4,00, 1,5, 1.085,50) stay refused, the 0.3.14 rule (Derrek, Dec 8 2026)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import costing, purchase  # noqa: E402
from brigadeos.db import Database, friendly_number  # noqa: E402
from brigadeos.ui_common import parse_number  # noqa: E402
from test_031 import make_app  # noqa: E402

ACCEPTED = {"4.00": 4.0, "4.0": 4.0, "4.": 4.0, ".5": 0.5, "4": 4.0, "4.01": 4.01,
            "1,085": 1085.0, "1 085": 1085.0, "1,085.50": 1085.5}
REFUSED = ("4,00", "4,0", "4,01", "1,5", "1.085,50", "4,000,5")


class Parser(unittest.TestCase):
    def test_dot_forms_and_thousands_commas_are_accepted(self):
        for text, want in ACCEPTED.items():
            self.assertEqual(friendly_number("amount", text), want, text)
            self.assertEqual(parse_number(text), want, text)
            self.assertEqual(costing.parse_new_amount(text), want, text)
            self.assertEqual(purchase._num(text), want, text)

    def test_decimal_commas_are_refused_with_the_0314_message(self):
        for text in REFUSED:
            with self.assertRaises(ValueError, msg=text) as e:
                friendly_number("amount", text)
            self.assertIn("must be a number, like 2. You typed '%s'." % text, str(e.exception))
            with self.assertRaises(ValueError, msg=text):
                parse_number(text)
            with self.assertRaises(costing.CostError, msg=text):
                costing.parse_new_amount(text)
            self.assertIsNone(purchase._num(text), text)


class LinesSaved(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.pork = self.db.add_item(dict(area="Cold", description="Pork shoulder", unit="kg",
                                          price=10))

    def test_recipe_manager_add_and_edit_ingredient(self):
        rid = self.db.add_recipe("Lyoner")
        for text, want in ACCEPTED.items():
            lid = self.db.add_costed_line(rid, self.pork, text, "kg")
            self.assertEqual(self.db.get_line(lid)["amount"], want, text)
            self.db.update_line(lid, amount="3", unit="kg")
            self.db.update_line(lid, amount=text, unit="kg")
            self.assertEqual(self.db.get_line(lid)["amount"], want, text)
            self.db.delete_line(lid)
        for text in REFUSED:
            with self.assertRaises(ValueError, msg=text):
                self.db.add_costed_line(rid, self.pork, text, "kg")

    def test_recipe_book_add_and_edit_ingredient_and_uncosted_line(self):
        rid = self.db.add_recipe("Lyoner book", is_uncosted=1)
        for text, want in ACCEPTED.items():
            self.db.add_text_line(rid, "Pork shoulder", text, "kg")
            lid = self.db.list_lines(rid)[-1]["id"]
            self.assertEqual(self.db.get_line(lid)["amount"], want, text)
            self.db.update_line(lid, text="Pork shoulder", amount="3", unit="kg")
            self.db.update_line(lid, text="Pork shoulder", amount=text, unit="kg")
            self.assertEqual(self.db.get_line(lid)["amount"], want, text)
        for text in REFUSED:
            with self.assertRaises(ValueError, msg=text):
                self.db.add_text_line(rid, "Pork shoulder", text, "kg")


class Dialogs(unittest.TestCase):
    def test_ingredient_dialogs_save_the_dot_forms(self):
        from brigadeos.ui_recipes import BookLineDialog, BookScreen, DishScreen, IngredientDialog
        app, db = make_app()
        try:
            pork = db.add_item(dict(area="Cold", description="Pork shoulder", unit="kg",
                                    price=10))
            for book in (False, True):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                app.show(BookScreen if book else DishScreen, rid, "recipe")
                app.update()
                scr = app.current
                cls = BookLineDialog if book else IngredientDialog
                for text in ("4.00", "4.0", "4.", ".5", "4.01"):
                    dlg = cls(scr, None)
                    app.update()
                    if book:
                        dlg.text.set("Pork shoulder")
                    else:
                        dlg.item_var.set([l for l in dlg.labels
                                          if l.startswith("Pork shoulder")][0])
                    dlg.unit.set("kg")
                    dlg.amount.set(text)
                    dlg.save()
                    app.update()
                    self.assertFalse(dlg.winfo_exists(), (book, text))   # saved and closed
                amounts = [ln["amount"] for ln in db.list_lines(rid)]
                self.assertEqual(amounts, [4.0, 4.0, 4.0, 0.5, 4.01], book)
        finally:
            app.destroy()


class SilentSkips(unittest.TestCase):
    """Batch yield and Portions: typing the number that is already shown (4.00 when it is 4)
    used to be dropped silently, so the box went back to automatic."""

    def _pump(self, app, sec=0.3):
        import time
        end = time.time() + sec
        while time.time() < end:
            app.update()
            time.sleep(0.02)

    def test_batch_yield_typed_equal_to_the_automatic_sum_is_kept_as_typed(self):
        from brigadeos.ui_recipes import BookScreen, DishScreen
        app, db = make_app()
        try:
            pork = db.add_item(dict(area="Cold", description="Pork shoulder", unit="kg",
                                    price=10))
            for book in (False, True):
                rid = db.add_recipe("Lyoner", is_uncosted=1 if book else 0)
                if book:
                    db.add_text_line(rid, "Pork shoulder", 4, "kg")
                else:
                    db.add_costed_line(rid, pork, 4, "kg")
                for text in ("4.00", "4.0", "4.", "4.01"):
                    db.update_recipe(rid, yield_amount=None, yield_unit="kg",
                                     yield_is_manual=0)
                    app.show(BookScreen if book else DishScreen, rid, "recipe")
                    app.update()
                    scr = app.current
                    scr.yield_var.set(text)
                    scr._yield_entry.event_generate("<FocusOut>")
                    self._pump(app)
                    r = db.get_recipe(rid)
                    self.assertEqual(r["yield_is_manual"], 1, (book, text))
                    self.assertAlmostEqual(r["yield_amount"], float(text), msg=(book, text))
        finally:
            app.destroy()

    def test_automatic_portions_typed_equal_to_the_shown_count_become_typed(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            rid = db.add_recipe("Lyoner")
            for text in ("4.00", "4.0", "4."):
                db.conn.execute("update recipes set portions=4, portions_is_manual=0 "
                                "where id=?", (rid,))
                db.conn.commit()
                app.show(DishScreen, rid, "recipe")
                app.update()
                scr = app.current
                scr.portions_var.set(text)
                scr._portions_entry.event_generate("<FocusOut>")
                self._pump(app)
                self.assertEqual(db.get_recipe(rid)["portions_is_manual"], 1, text)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
