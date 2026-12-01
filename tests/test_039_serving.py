# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Fix after 0.3.9-beta: a dish with a Serving size but no saved serving unit (the box only
showed "g") could not be printed or saved as a PDF: "Unknown unit 'None'". Seen on Beer
Bread after Wheat was added; the allergen was not the cause."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from brigadeos import costing, pdf, units  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def beer_bread(db, allergens=None, cross=None, serving_unit=None, yield_unit="keep"):
    flour = db.add_item(dict(area="Dry", description="AP flour", unit="kg", price=18,
                             purchase_weight=10, weight_unit="kg", allergens=allergens))
    beer = db.add_item(dict(area="Bar", description="Lager", unit="can", price=24,
                            pack_count=24, pack_size="can", purchase_weight=24,
                            weight_unit="can"))
    r = db.add_recipe("Beer Bread", portions=8, cross_contact=cross)
    db.add_costed_line(r, flour, 375, "g")
    db.add_costed_line(r, beer, 1, "can")
    db.add_text_line(r, "Salt to taste")
    db.add_step(r, "Heat the oven to 190 C.")
    db.add_step(r, "Mix, pour into a buttered tin and bake 50 minutes.")
    # Older screens saved the size but never the unit the box showed.
    db.conn.execute("UPDATE recipes SET serving_size=?, serving_unit=? WHERE id=?",
                    (120, serving_unit, r))
    if yield_unit != "keep":
        db.conn.execute("UPDATE recipes SET yield_amount=900, yield_unit=?, "
                        "yield_is_manual=1 WHERE id=?", (yield_unit, r))
    db.conn.commit()
    return r


def drawn(fn, db, r, **kw):
    seen = []
    real = pdf.PDF.text

    def spy(self, x, y, s, *a, **k):
        seen.append(s)
        return real(self, x, y, s, *a, **k)
    path = os.path.join(tempfile.mkdtemp(), "out.pdf")
    with mock.patch.object(pdf.PDF, "text", spy):
        fn(db, r, path, **kw)
    assert os.path.getsize(path) > 500
    return seen


def new_db():
    db = Database(":memory:")
    db.set_currency("$")
    return db


class BlankServingUnitPrints(unittest.TestCase):
    def test_every_blank_unit_both_printouts(self):
        for unit in (None, "", "None"):
            for fn, label in ((pdf.recipe_pdf, "Serving: 120"),
                              (pdf.cost_card_pdf, "Serving size: 120")):
                with self.subTest(unit=unit, fn=fn.__name__):
                    db = new_db()
                    r = beer_bread(db, "Wheat", serving_unit=unit)
                    sub = [s for s in drawn(fn, db, r) if "Portions" in s][0]
                    self.assertIn(label, sub)
                    self.assertNotIn("None", sub)

    def test_beer_bread_allergens_cross_contact_matrix(self):
        for allergens in (None, "Wheat"):
            for cross in (None, "Shared oven with the fish pies"):
                for fn in (pdf.recipe_pdf, pdf.cost_card_pdf):
                    for system in ("Metric", "US"):
                        with self.subTest(a=allergens, c=cross, fn=fn.__name__, s=system):
                            db = new_db()
                            r = beer_bread(db, allergens, cross)
                            seen = drawn(fn, db, r, system=system)
                            self.assertEqual("Contains: Wheat" in seen, bool(allergens))
                            self.assertEqual(cross in seen if cross else False, bool(cross))

    def test_scaled_copy_with_blank_units(self):
        for unit in (None, "", "None"):
            for fn in (pdf.recipe_pdf, pdf.cost_card_pdf):
                with self.subTest(unit=unit, fn=fn.__name__):
                    db = new_db()
                    r = beer_bread(db, "Wheat", serving_unit=unit, yield_unit=unit)
                    seen = drawn(fn, db, r, factor=2.0)
                    note = [s for s in seen if s.startswith("Scaled copy")]
                    self.assertTrue(note)
                    self.assertNotIn("None", note[0])

    def test_a_real_unit_still_converts(self):
        db = new_db()
        r = beer_bread(db, serving_unit="g")
        db.update_recipe(r, serving_size=1500)
        self.assertIn("Serving: 1.5 kg",
                      [s for s in drawn(pdf.recipe_pdf, db, r) if "Portions" in s][0])

    def test_old_unknown_line_unit_does_not_stop_the_cost_card(self):
        db = new_db()
        r = beer_bread(db, serving_unit="g")
        db.conn.execute("UPDATE recipe_lines SET unit='scoop' WHERE kind='costed' AND "
                        "recipe_id=? AND position=(SELECT MIN(position) FROM recipe_lines "
                        "WHERE recipe_id=?)", (r, r))
        db.conn.commit()
        drawn(pdf.recipe_pdf, db, r)
        seen = drawn(pdf.cost_card_pdf, db, r)
        self.assertTrue(any(s.startswith("Not costed: ") for s in seen))


class SafeDisplay(unittest.TestCase):
    def test_display_safe(self):
        self.assertEqual(units.display_safe(120, None), (120, ""))
        self.assertEqual(units.display_safe(120, ""), (120, ""))
        self.assertEqual(units.display_safe(120, "None"), (120, ""))
        self.assertEqual(units.display_safe(120, "scoop"), (120, "scoop"))
        self.assertEqual(units.display_safe(1500, "g"), (1.5, "kg"))
        with self.assertRaises(units.UnitError):
            units.display(120, None)          # the strict one is unchanged

    def test_saving_never_stores_the_word_none(self):
        db = new_db()
        r = db.add_recipe("Dish", portions=1)
        for unit in (None, "", "None", "none", "  "):
            db.update_recipe(r, serving_size=100, serving_unit=unit)
            self.assertIsNone(db.get_recipe(r)["serving_unit"])
            db.update_recipe(r, yield_amount=100, yield_unit=unit)
            self.assertIsNone(db.get_recipe(r)["yield_unit"])
        with self.assertRaises(ValueError):
            db.update_recipe(r, serving_unit="scoop")


@gui
class ServingSizeSavesItsUnit(unittest.TestCase):
    def test_typing_a_serving_size_saves_the_unit_shown(self):
        from tkinter import ttk
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            r = db.add_recipe("Garlic Chicken", portions=4)
            app.show(DishScreen, r, "cost")
            app.update()
            scr = app.current
            self.assertEqual(scr.unit_vars["serving_unit"].get(), "g")   # shown, not saved
            self.assertIsNone(db.get_recipe(r)["serving_unit"])
            box = [w for w in scr.body.winfo_children()[0].winfo_children()
                   if isinstance(w, ttk.Entry) and not isinstance(w, ttk.Combobox)
                   and w.grid_info().get("row") == 0
                   and w.grid_info().get("column") == 3][0]               # Serving size
            box.delete(0, "end")
            box.insert(0, "250")
            box.focus_force()
            app.update()
            box.event_generate("<Return>", when="now")
            app.update()
            rec = db.get_recipe(r)
            self.assertEqual((rec["serving_size"], rec["serving_unit"]), (250, "g"))
            path = os.path.join(tempfile.mkdtemp(), "x.pdf")
            scr.write_pdf(path)
            scr.write_pdf(path, view="cost")
        finally:
            app.destroy()

    def test_print_and_save_work_on_an_old_blank_unit(self):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        try:
            r = beer_bread(db, "Wheat", serving_unit=None)
            for view in ("recipe", "cost"):
                app.show(DishScreen, r, view)
                app.update()
                scr = app.current
                if view == "cost":
                    self.assertEqual(scr.unit_vars["serving_unit"].get(), "g")
                scr.write_pdf(os.path.join(tempfile.mkdtemp(), "x.pdf"))
                self.assertIsNone(getattr(app, "last_error", None))
        finally:
            app.destroy()


class Version(unittest.TestCase):
    def test_0_3_10(self):
        from brigadeos import __version__
        self.assertEqual(__version__, "0.3.10-beta")
        root = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(root, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertLess(log.index("## 0.3.10-beta"), log.index("## 0.3.9-beta"))
        for name in ("README.md", "INSTALL.md"):
            with open(os.path.join(root, name), encoding="utf-8") as fh:
                self.assertIn("0.3.10-beta", fh.read())


if __name__ == "__main__":
    unittest.main()
