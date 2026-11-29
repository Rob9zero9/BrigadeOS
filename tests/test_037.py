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


# ======================================================================
DEREK = [("Flour", 600), ("Beer", 462), ("Salt", 12), ("Yeast", 4)]


class BakersWeightsFirst(unittest.TestCase):
    def test_flour_600_beer_462_salt_12_yeast_4(self):
        from brigadeos import bakers
        rows, how = bakers.pick_flour([dict(name=n, weight=w) for n, w in DEREK])
        self.assertEqual(how, "name")
        done, flour, dough, total, steps = bakers.percentages(rows)
        self.assertEqual([bakers.pct_text(r["pct"]) for r in done], ["100", "77", "2", "0.67"])
        self.assertEqual(bakers.pct_text(total), "179.67")
        self.assertEqual(dough, 1078)
        self.assertIn("Beer: 462 ÷ 600 = 0.77 → × 100 = 77%", steps)
        self.assertIn("Yeast: 4 ÷ 600 = 0.0067 → × 100 = 0.67%", steps)
        self.assertIn("Total = 100 + 77 + 2 + 0.67 = 179.67%", steps)

    def test_flour_is_found_by_name_or_first_line_and_a_tick_wins(self):
        from brigadeos import bakers
        rows, how = bakers.pick_flour([dict(name="Water", weight=700),
                                       dict(name="Bread Flour", weight=800),
                                       dict(name="whole wheat flour", weight=200)])
        self.assertEqual(how, "name")
        self.assertEqual([r["flour"] for r in rows], [False, True, True])
        rows, how = bakers.pick_flour([dict(name="Tipo 00", weight=500),
                                       dict(name="Water", weight=300)])
        self.assertEqual((how, rows[0]["flour"], rows[1]["flour"]), ("first", True, False))
        rows, how = bakers.pick_flour([dict(name="Flour", weight=500),
                                       dict(name="Rye", flour=True, weight=100)])
        self.assertEqual((how, rows[0]["flour"], rows[1]["flour"]), ("ticked", False, True))


@gui
class BakersScreenLive(unittest.TestCase):
    def open(self):
        from brigadeos.ui_bakers import BakersScreen
        app, _db = make_app()
        app.show(BakersScreen)
        app.update()
        return app, app.current

    def test_typing_weights_works_out_the_percent_live(self):
        app, scr = self.open()
        try:
            for ln, (n, w) in zip(scr.lines, DEREK):
                ln["name"].set(n)
                ln["weight"].set(str(w))
            app.update()
            self.assertEqual([ln["pct"].get() for ln in scr.lines[:4]],
                             ["100", "77", "2", "0.67"])
            self.assertIn("Total 179.67%", scr.total.cget("text"))
            self.assertIn("Flour (100%): Flour", scr.flour_note.cget("text"))
            self.assertIn("found by its name", scr.flour_note.cget("text"))
            self.assertEqual(str(scr.lines[0]["pct_entry"].cget("style")), "Flour.TEntry")
            self.assertFalse(scr.lines[0]["flour"].get())      # nothing ticked for them
            scr.lines[1]["weight"].set("500")                  # change one: % follows
            app.update()
            self.assertEqual(scr.lines[1]["pct"].get(), "83.33")
            scr.lines[2]["weight"].set("1o")                   # a typo: a plain message
            app.update()
            self.assertIn("must be a number", scr.error.cget("text"))
            self.assertIn("1o", scr.error.cget("text"))
            self.assertEqual(scr.total.cget("text"), "")
        finally:
            app.destroy()

    def test_flour_checkbox_is_labelled_and_wins(self):
        app, scr = self.open()
        try:
            self.assertEqual(str(scr.lines[0]["flour_cb"].cget("text")), "Flour")
            self.assertTrue(any("Flour (The 100%)" in t for t in texts(scr)))
            for ln, (n, w) in zip(scr.lines, [("Water", 650), ("Rye", 1000)]):
                ln["name"].set(n)
                ln["weight"].set(str(w))
            app.update()
            self.assertEqual(scr.lines[0]["pct"].get(), "100")   # first line, nothing named
            self.assertIn("first line", scr.flour_note.cget("text"))
            scr.lines[1]["flour"].set(True)
            app.update()
            self.assertEqual((scr.lines[0]["pct"].get(), scr.lines[1]["pct"].get()),
                             ("65", "100"))
        finally:
            app.destroy()

    def test_percent_to_weights_still_works(self):
        app, scr = self.open()
        try:
            for ln, (n, p) in zip(scr.lines, [("Flour", "100"), ("Beer", "77"), ("Salt", "2")]):
                ln["name"].set(n)
                ln["pct"].set(p)
            app.update()
            self.assertEqual(scr.lines[1]["pct"].get(), "77")      # names alone change nothing
            scr.flour_w.set("1000")
            scr.work_weights()
            app.update()
            self.assertEqual([ln["weight"].get() for ln in scr.lines[:3]], ["1000", "770", "20"])
            self.assertEqual(scr.error.cget("text"), "")
        finally:
            app.destroy()


# ======================================================================
@gui
class ArrowKeys(unittest.TestCase):
    def key(self, app, w, keysym):
        w.focus_force()
        app.update()
        w.event_generate(f"<{keysym}>")
        app.update()
        return app.focus_get()

    def test_bakers_grid_up_down_stay_in_the_column(self):
        from brigadeos.ui_bakers import BakersScreen
        app, _db = make_app()
        try:
            app.show(BakersScreen)
            app.update()
            cells = app.current.cells
            self.assertIs(self.key(app, cells[0][1], "Down"), cells[1][1])
            self.assertIs(self.key(app, cells[1][1], "Up"), cells[0][1])
            self.assertIs(self.key(app, cells[0][2], "Down"), cells[1][2])
        finally:
            app.destroy()

    def test_left_right_move_at_the_edge_of_the_text_only(self):
        from brigadeos.ui_bakers import BakersScreen
        app, _db = make_app()
        try:
            app.show(BakersScreen)
            app.update()
            cells = app.current.cells
            app.current.lines[0]["name"].set("Flour")
            e = cells[0][0]
            e.focus_force(); app.update()
            e.selection_clear(); e.icursor(2)
            self.assertIs(self.key(app, e, "Right"), e)          # inside the text: stays
            self.assertEqual(e.index("insert"), 3)
            e.icursor("end")
            self.assertIs(self.key(app, e, "Right"), cells[0][1])  # at the end: next box
            w = cells[0][1]
            w.selection_clear(); w.icursor(0)
            self.assertIs(self.key(app, w, "Left"), cells[0][0])   # at the start: back
        finally:
            app.destroy()

    def test_left_right_in_an_inventory_form(self):
        from brigadeos.ui import ItemDialog
        app, _db = make_app()
        try:
            ItemDialog(app, "Dry", None, lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            desc = [w for w in _walk_all(dlg) if w.winfo_class() == "TEntry"
                    and str(w.cget("textvariable")) == str(dlg.v["description"])][0]
            desc.focus_force(); app.update()
            desc.selection_clear(); desc.icursor("end")
            nxt = self.key(app, desc, "Right")
            self.assertIsNot(nxt, desc)
            nxt.selection_clear() if nxt.winfo_class() != "TCombobox" else None
            if nxt.winfo_class() == "TEntry":
                nxt.icursor(0)
            self.assertIs(self.key(app, nxt, "Left"), desc)
        finally:
            app.destroy()


def _walk_all(w):
    yield w
    for c in w.winfo_children():
        yield from _walk_all(c)


if __name__ == "__main__":
    unittest.main()
