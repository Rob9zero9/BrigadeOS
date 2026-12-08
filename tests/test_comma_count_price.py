"""Inventory Count (set_on_hand) and the Menu Price box (parse_price) follow the
friendly_number comma rule (Derrek, Dec 8 2026): thousands commas like "1,085" are read as
1085; decimal commas like "4,00", "1,5", "12,34" and "1.085,50" are refused with the friendly
message, never turned into another number and never saved as no price."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos.db import Database, friendly_number  # noqa: E402
from brigadeos.ui_menu import parse_price  # noqa: E402
from test_031 import dialogs, make_app  # noqa: E402

THOUSANDS = {"1,085": 1085.0, "2,890": 2890.0, "4,000": 4000.0, "1,234,567.5": 1234567.5,
             "1 085": 1085.0}
DOTS = {"4.00": 4.0, "4.0": 4.0, "4.": 4.0, ".5": 0.5, "0.5": 0.5, "4": 4.0, "4.01": 4.01}
DECIMAL_COMMAS = ("4,00", "4,0", "4,01", "1,5", "12,34", "1.085,50", "4,000,5")


def _friendly(key, text):
    try:
        return friendly_number(key, text)
    except ValueError as e:
        return str(e)


class OnHand(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.i = self.db.add_item(dict(area="Dry", description="Flour", unit="kg", on_hand=7))

    def test_thousands_commas_and_dot_decimals_are_saved(self):
        for text, want in dict(THOUSANDS, **DOTS).items():
            self.db.set_on_hand(self.i, text)
            self.assertEqual(self.db.get_item(self.i)["on_hand"], want, text)

    def test_decimal_commas_are_refused_with_the_friendly_message_and_nothing_changes(self):
        for text in DECIMAL_COMMAS:
            with self.assertRaises(ValueError, msg=text) as e:
                self.db.set_on_hand(self.i, text)
            self.assertEqual(str(e.exception), _friendly("on_hand", text), text)
            self.assertIn("On hand must be a number, like 3. You typed '%s'." % text,
                          str(e.exception))
            self.assertEqual(self.db.get_item(self.i)["on_hand"], 7.0, text)

    def test_matches_friendly_number_for_every_comma_form(self):
        for text in DECIMAL_COMMAS + tuple(THOUSANDS) + tuple(DOTS) + (
                "1,085,", "1,,000", "1,0000", "1234,567", "-2", "abc", "nan"):
            self.db.conn.execute("UPDATE items SET on_hand=7 WHERE id=?", (self.i,))
            try:
                self.db.set_on_hand(self.i, text)
                got = ("ok", self.db.get_item(self.i)["on_hand"])
            except ValueError as e:
                got = ("err", str(e))
            want = _friendly("on_hand", text)
            if isinstance(want, str):
                self.assertEqual(got, ("err", want), text)
            else:
                self.assertEqual(got, ("ok", want), text)

    def test_blank_zero_and_numbers_as_before(self):
        for bad in ("", "  ", None):
            with self.assertRaises(ValueError) as e:
                self.db.set_on_hand(self.i, bad)
            self.assertEqual(str(e.exception), "Type the amount on hand (0 if there is none).")
        self.db.set_on_hand(self.i, 0)
        self.assertEqual(self.db.get_item(self.i)["on_hand"], 0.0)
        self.db.set_on_hand(self.i, 2.5)
        self.assertEqual(self.db.get_item(self.i)["on_hand"], 2.5)


class MenuPriceParser(unittest.TestCase):
    def test_thousands_commas_dot_decimals_and_currency_signs(self):
        for text, want in dict(THOUSANDS, **DOTS).items():
            self.assertEqual(float(parse_price(text)), want, text)
        for text, want in {"$12.50": 12.5, "$1,085.50": 1085.5, "₩1,395": 1395.0,
                           "€ 12.50": 12.5, "£3.25": 3.25}.items():
            self.assertEqual(float(parse_price(text)), want, text)
        for blank in ("", "   ", "$", None):
            self.assertEqual(parse_price(blank), "", repr(blank))

    def test_decimal_commas_are_refused_with_the_friendly_menu_price_message(self):
        for text in DECIMAL_COMMAS + ("$12,50", "₩1,5"):
            with self.assertRaises(ValueError, msg=text) as e:
                parse_price(text)
            self.assertIn("Menu price must be a number, like 12.50. You typed '%s'." % text,
                          str(e.exception))

    def test_bad_prices_that_used_to_be_saved_as_no_price_are_refused(self):
        for text in ("abc", "nan", "inf", "-2", "1.2.3"):
            with self.assertRaises(ValueError, msg=text):
                parse_price(text)


class Screens(unittest.TestCase):
    def test_inventory_count_shows_the_error_and_keeps_the_count(self):
        from brigadeos.ui_count import CountScreen
        app, db = make_app()
        try:
            i = db.add_item(dict(area="Dry", description="Flour", unit="kg", on_hand=7))
            app.show(CountScreen)
            app.update()
            scr = app.current
            tree = scr.trees["Dry"]
            tree.selection_set(str(i))
            app.update()
            for text in DECIMAL_COMMAS:
                scr.count_var.set(text)
                scr.save_next()
                app.update()
                self.assertIn("You typed '%s'." % text, scr.status.cget("text"), text)
                self.assertEqual(db.get_item(i)["on_hand"], 7.0, text)
                self.assertEqual(tree.selection(), (str(i),), text)   # did not move on
            scr.count_var.set("1,085")
            scr.save_next()
            app.update()
            self.assertEqual(db.get_item(i)["on_hand"], 1085.0)
        finally:
            app.destroy()

    def _menu_dialog(self, app, db, price):
        from brigadeos.ui_menu import MenuItemDialog
        rid = db.add_recipe("Lyoner", portions=1)
        mid = db.add_menu_item(name="Lyoner", section="Mains", recipe_id=rid, menu_price=price)
        MenuItemDialog(app, db.get_menu_item(mid), "Mains", lambda: None)
        app.update()
        return mid, dialogs(app)[-1]

    def test_menu_item_dialog_refuses_a_decimal_comma_and_keeps_the_saved_price(self):
        app, db = make_app()
        try:
            mid, dlg = self._menu_dialog(app, db, 18.0)
            for text in DECIMAL_COMMAS:
                dlg.price_var.set(text)
                app.update()
                with mock.patch("brigadeos.ui_menu.messagebox.showerror") as err:
                    dlg.save()
                app.update()
                self.assertTrue(err.called, text)
                self.assertIn("You typed '%s'." % text, err.call_args[0][1], text)
                self.assertTrue(dlg.winfo_exists(), text)            # stays open
                self.assertEqual(db.get_menu_item(mid)["menu_price"], 18.0, text)
            dlg.price_var.set("$1,085.50")
            dlg.save()
            app.update()
            self.assertFalse(dlg.winfo_exists())                     # saved and closed
            self.assertEqual(db.get_menu_item(mid)["menu_price"], 1085.5)
        finally:
            app.destroy()

    def test_menu_item_dialog_blank_price_still_clears_it_and_existing_price_resaves(self):
        app, db = make_app()
        try:
            mid, dlg = self._menu_dialog(app, db, 18.0)
            self.assertEqual(dlg.price_var.get(), "18.00")
            dlg.save()                                               # unchanged price
            app.update()
            self.assertEqual(db.get_menu_item(mid)["menu_price"], 18.0)
            mid2, dlg2 = self._menu_dialog(app, db, 18.0)
            dlg2.price_var.set("")
            dlg2.save()
            app.update()
            self.assertIsNone(db.get_menu_item(mid2)["menu_price"])
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
