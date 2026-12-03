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

    def test_unit_cost_per_gram_in_won_shows_per_kg(self):
        u = rules.unit_cost_text
        self.assertEqual(u(8.9, "g", "₩"), "₩8,900/kg")        # not ₩9/g
        self.assertEqual(u(1.2, "mL", "₩"), "₩1,200/L")
        self.assertEqual(u(1500, "ea", "₩"), "₩1,500/ea")
        self.assertEqual(u(0.0089, "g", "$"), "$0.0089/g")    # dollars as before
        self.assertEqual(u(None, "g", "₩"), "—")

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

    def test_kimchi_jjigae_line_costs_add_up_per_kg(self):
        db = won_db()
        k = db.add_item(dict(area="Cold", description="Kimchi", unit="kg", price=8900,
                             purchase_weight=1, weight_unit="kg"))
        r = db.add_recipe("Jjigae", portions=4)
        db.add_costed_line(r, k, 600, "g")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "c.pdf")
            pdf.cost_card_pdf(db, r, path)
            data = open(path, "rb").read()
        self.assertIn(b"8,900/kg", data)
        self.assertIn(b"5,340", data)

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
            # the currency box is on screen in Settings
            from brigadeos.ui_settings import SettingsScreen
            app.show(SettingsScreen)
            app.update()
            cb = app.current.cur_cb
            self.assertTrue(cb.winfo_viewable())
            top = cb.winfo_containing(cb.winfo_rootx() + 5, cb.winfo_rooty() + 5)
            self.assertIs(top, cb)                         # not hidden behind its row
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


# ======================================================================
@gui
class BarAndChemicalForm(unittest.TestCase):
    def dlg(self, area, item=None):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, area, item, lambda: None)
        app.update()
        return app, db, dialogs(app)[-1]

    def unit_box(self, dlg):
        from brigadeos import units
        boxes = [w for w in _walk_all(dlg) if w.winfo_class() == "TCombobox"
                 and str(w.cget("textvariable")) == str(dlg.v["each_unit"])]
        self.assertEqual(len(boxes), 1)
        return boxes[0], units

    def test_one_litre_bottle_fills_purchase_volume(self):
        app, db, dlg = self.dlg("Bar")
        try:
            dlg.v["description"].set("Vodka")
            dlg.v["unit"].set("btl")
            dlg.v["pack_count"].set("1")
            dlg.v["pack_size"].set("btl")
            dlg.v["each_size"].set("1")
            dlg.v["each_unit"].set("L")
            app.update()
            self.assertEqual((dlg.v["each_size"].get(), dlg.v["each_unit"].get()),
                             ("1", "L"))
            dlg.v["price"].set("25")
            dlg.save()
            app.update()
            it = db.list_items("Bar")[0]
            self.assertEqual((it["purchase_weight"], it["weight_unit"], it["pack_size"]),
                             (1.0, "L", "btl"))
        finally:
            app.destroy()

    def test_purchase_unit_box_offers_only_weights_and_volumes(self):
        app, db, dlg = self.dlg("Bar")
        try:
            cb, units = self.unit_box(dlg)
            vals = list(cb.cget("values"))
            # 0.3.8: the one standard list (it was weights and volumes only in 0.3.7)
            self.assertEqual(vals, units.STANDARD_UNITS)
        finally:
            app.destroy()

    def test_chemical_starts_in_litres_and_food_in_kg(self):
        app, db, dlg = self.dlg("Chemical")
        try:
            self.assertEqual(dlg.v["each_unit"].get(), "L")
            dlg.v["area"].set("Dry")
            app.update()
            self.assertEqual(dlg.v["each_unit"].get(), "kg")
            dlg.v["area"].set("Chemical")
            app.update()
            self.assertEqual(dlg.v["weight_unit"].get(), "L")
            dlg.v["purchase_weight"].set("5")
            dlg.v["weight_unit"].set("gal")
            dlg.v["area"].set("Dry")                     # a typed amount and unit are kept
            app.update()
            self.assertEqual(dlg.v["weight_unit"].get(), "gal")
        finally:
            app.destroy()

    def test_friendly_message_for_a_unit_not_on_the_list(self):
        # 0.3.8: a count (bottle) is fine now; a unit not on the list gets a plain message
        from brigadeos.db import clean_item
        ok = clean_item(dict(area="Bar", description="Vodka", unit="btl", purchase_weight=1,
                             weight_unit="btl"))
        self.assertEqual((ok["unit"], ok["weight_unit"]), ("btl", "btl"))
        with self.assertRaises(ValueError) as e:
            clean_item(dict(area="Bar", description="Vodka", unit="btl", purchase_weight=1,
                            weight_unit="jeroboam"))
        msg = str(e.exception)
        self.assertIn("unit from the list", msg)
        self.assertNotIn("Traceback", msg)


class SDSList(unittest.TestCase):
    def test_pdf_lists_every_chemical_with_its_link(self):
        db = Database(":memory:")
        db.set_currency("$")
        db.add_item(dict(area="Chemical", description="Clorox Regular Bleach", unit="L",
                         vendor="Costco", sds="https://www.thecloroxcompany.com/wp-content/"
                         "uploads/2022/08/cloroxregular-bleach12015-06-12.pdf"))
        db.add_item(dict(area="Chemical", description="Quat sanitizer", unit="L",
                         vendor="Ecolab", sds="sds/quat.pdf"))           # a 0.3.6 attached file
        db.add_item(dict(area="Chemical", description="Oven cleaner", unit="ea"))
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.pdf")
            pdf.sds_list_pdf(db, path)
            data = open(path, "rb").read()
        self.assertTrue(data.startswith(b"%PDF"))
        for t in (b"SDS List", b"Item", b"Vendor", b"Storage Area", b"SDS Link",
                  b"Clorox Regular Bleach", b"Costco", b"Chemical", b"thecloroxcompany",
                  b"Quat sanitizer", b"sds/quat.pdf", b"None yet: ask the vendor",
                  b"3 chemical items"):
            self.assertIn(t, data)
        self.assertNotIn(b"(Flour)", data)

    def test_old_attached_file_still_shows_and_saves(self):
        from brigadeos import sds
        db = Database(":memory:")
        i = db.add_item(dict(area="Chemical", description="Quat", unit="L", sds="sds/q.pdf"))
        self.assertEqual(db.get_item(i)["sds"], "sds/q.pdf")
        self.assertEqual(sds.describe("sds/q.pdf"), "File")
        db.update_item(i, dict(db.get_item(i), on_hand=2))
        self.assertEqual(db.get_item(i)["sds"], "sds/q.pdf")


@gui
class SDSScreens(unittest.TestCase):
    def test_form_has_a_link_box_only_and_old_paths_show_as_text(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            i = db.add_item(dict(area="Chemical", description="Quat", unit="L",
                                 sds="sds/quat.pdf"))
            ItemDialog(app, "Chemical", db.get_item(i), lambda: None)
            app.update()
            dlg = dialogs(app)[-1]
            shown = texts(dlg)
            for gone in ("Attach File…", "Open / Print"):
                self.assertNotIn(gone, shown)
            self.assertEqual(dlg.v["sds"].get(), "sds/quat.pdf")
            self.assertFalse(hasattr(dlg, "attach_sds"))
            dlg.save()
            app.update()
            self.assertEqual(db.get_item(i)["sds"], "sds/quat.pdf")
        finally:
            app.destroy()

    def test_inventory_export_sds_list_button(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            db.add_item(dict(area="Chemical", description="Bleach", unit="L",
                             sds="https://example.com/bleach.pdf"))
            app.show(InventoryScreen)
            app.update()
            # 0.3.14: Inventory > Tools ▾ > Export SDS List
            self.assertIn("Tools ▾", texts(app.current))
            menu = app.current.tools_menu
            self.assertIn("Export SDS List",
                          [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)])
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "SDS List.pdf")
                self.assertEqual(app.current.export_sds(path), path)
                self.assertIn(b"example.com/bleach.pdf", open(path, "rb").read())
            self.assertIn("SDS List saved", app.current.hint.cget("text"))
        finally:
            app.destroy()


# ======================================================================
class MilliliterSpelling(unittest.TestCase):
    def test_lists_say_mL_and_ml_typed_is_accepted(self):
        from brigadeos import units
        self.assertIn("mL", units.MASTER_UNITS)
        self.assertNotIn("ml", units.MASTER_UNITS)
        self.assertEqual(units.POUR_UNITS, ["fl oz", "mL"])
        for typed in ("ml", "ML", " ml ", "mL"):
            self.assertEqual(units.normalize(typed), "mL")
        self.assertEqual(units.convert(1, "L", "ml"), 1000)
        self.assertEqual(units.display(750, "ml"), (750, "mL"))
        db = Database(":memory:")
        i = db.add_item(dict(area="Bar", description="Wine", unit="ml", price=30,
                             purchase_weight=750, weight_unit="ml", pour_size=150,
                             pour_unit="ml"))
        it = db.get_item(i)
        self.assertEqual((it["unit"], it["weight_unit"], it["pour_unit"]), ("mL", "mL", "mL"))
        r = db.add_recipe("Sauce")
        ln = db.add_costed_line(r, i, 100, "ml")
        self.assertEqual(db.get_line(ln)["unit"], "mL")
        t = db.add_text_line(r, "Water", 250, "ml")
        self.assertEqual(db.get_line(t)["unit"], "mL")
        self.assertEqual(rules.pack_size_amount("750 ml bottle"), (750, "mL"))

    def test_an_0_3_6_file_with_ml_is_upgraded_after_a_safety_copy(self):
        import sqlite3
        from brigadeos.db import SCHEMA_VERSION
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "brigadeos.db")
            db = Database(path)
            db.set_currency("$")
            i = db.add_item(dict(area="Bar", description="Gin", unit="btl", price=30,
                                 purchase_weight=750, weight_unit="mL", pour_size=44,
                                 pour_unit="mL", pack_size="750 mL bottle"))
            r = db.add_recipe("Gimlet")
            db.add_costed_line(r, i, 60, "mL")
            db.close()
            c = sqlite3.connect(path)                 # make it look like a 0.3.6 file
            c.execute("UPDATE items SET weight_unit='ml', pour_unit='ml', "
                      "pack_size='750 ml bottle'")
            c.execute("UPDATE recipe_lines SET unit='ml'")
            c.execute("PRAGMA user_version=8")
            c.commit()
            c.close()
            db = Database(path)
            it = db.get_item(i)
            self.assertEqual((it["weight_unit"], it["pour_unit"], it["pack_size"]),
                             ("mL", "mL", "750 mL bottle"))
            self.assertEqual(db.list_lines(r)[0]["unit"], "mL")
            self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                             SCHEMA_VERSION)
            snaps = os.listdir(os.path.join(d, "snapshots"))
            self.assertTrue(any(n.startswith("before-upgrade-") for n in snaps), snaps)
            old = sqlite3.connect(os.path.join(d, "snapshots", snaps[0]))
            self.assertEqual(old.execute("SELECT weight_unit FROM items").fetchone()[0], "ml")
            old.close()
            db.close()
            n = len(os.listdir(os.path.join(d, "snapshots")))
            Database(path).close()                     # opening again: no second copy
            self.assertEqual(len(os.listdir(os.path.join(d, "snapshots"))), n)


def _have_pillow():
    try:
        import PIL  # noqa: F401
        return True
    except ImportError:
        return False


@unittest.skipUnless(_have_pillow(), "needs Pillow")
class CrispIcon(unittest.TestCase):
    def test_small_icons_are_drawn_on_whole_pixels(self):
        from PIL import Image
        from brigadeos import ui
        folder = os.path.join(os.path.dirname(__file__), "..", "brigadeos", "assets", "icon")
        for size in (16, 24, 32, 48):
            im = Image.open(os.path.join(folder, f"brigadeos-{size}.png")).convert("RGBA")
            self.assertEqual(im.size, (size, size))
            px = list(im.getdata())
            self.assertTrue(all(a in (0, 255) for *_rgb, a in px), size)   # no soft edges
            colors = {p for p in px if p[3]}
            self.assertLessEqual(len(colors), 5, (size, colors))          # no blur greys
            self.assertIn((255, 255, 255, 255), colors)
            self.assertIn((0, 0, 0, 255), colors)
            # the hat is the same on both sides
            mid = size // 2
            self.assertEqual([px[mid * size + x][:3] for x in range(size)],
                             [px[mid * size + size - 1 - x][:3] for x in range(size)])
        self.assertEqual(sorted(ui.ICON_SIZES), [16, 24, 32, 48, 64, 128, 256])


@gui
class IconOnWindow(unittest.TestCase):
    def test_every_size_goes_to_iconphoto(self):
        from unittest import mock
        from brigadeos.ui import App
        seen = []
        real = App.iconphoto

        def spy(self, default, *imgs):
            seen.extend(int(i.width()) for i in imgs)
            return real(self, default, *imgs)
        with mock.patch.object(App, "iconphoto", spy):
            app, _db = make_app()
        try:
            self.assertEqual(sorted(seen), [16, 24, 32, 48, 64, 128, 256])
        finally:
            app.destroy()


@gui
class NarrowInventory(unittest.TestCase):
    def test_bar_tab_scrolls_sideways_on_a_1024_screen(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app("1004x678+0+0")
        try:
            db.add_item(dict(area="Bar", description="Lager", unit="half keg", price=120,
                             purchase_weight=15.5, weight_unit="gal", pour_size=16,
                             pour_unit="fl oz"))
            app.show(InventoryScreen)
            app.update()
            scr = app.current
            scr.nb.select(rules.AREAS.index("Bar"))
            app.update()
            tree = scr.trees["Bar"]
            self.assertTrue(tree.hsb.winfo_ismapped())
            first, last = tree.xview()
            self.assertLess(last - first, 1.0)              # wider than the window...
            tree.xview_moveto(1.0)
            app.update()
            self.assertAlmostEqual(tree.xview()[1], 1.0)    # ...and the rest can be reached
            app.geometry("1200x760+0+0")                    # a wide window: no bar
            scr.nb.select(rules.AREAS.index("Dry"))
            app.update()
            self.assertFalse(scr.trees["Dry"].hsb.winfo_ismapped())
            app.geometry("1004x678+0+0")
            scr.nb.select(rules.AREAS.index("Bar"))
            app.update()
            # nothing is pushed off the bottom of the window
            bar_btn = [w for w in _walk_all(scr) if w.winfo_class() == "TButton"
                       and w.cget("text") == "Add Item"][0]
            self.assertLessEqual(bar_btn.winfo_rooty() + bar_btn.winfo_height(),
                                 app.winfo_rooty() + app.winfo_height())
        finally:
            app.destroy()


class Version(unittest.TestCase):
    def test_version_and_credit(self):
        from pathlib import Path
        from brigadeos import __version__
        from brigadeos.db import SCHEMA_VERSION
        root = Path(__file__).resolve().parents[1]
        self.assertGreaterEqual(tuple(int(x) for x in __version__.split("-")[0].split(".")),
                                (0, 3, 7))
        self.assertGreaterEqual(SCHEMA_VERSION, 9)
        self.assertIn("0.3.7-beta", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
        src = (root / "brigadeos" / "ui_settings.py").read_text(encoding="utf-8")
        self.assertIn("Cooked up by Robert & Grok Bot", src)


# ======================================================================
def _ui_strings():
    """Every fixed button, checkbox, menu and window-title text in the screen code:
    (file, line, text). Includes the (text, command) lists that buttons are made from."""
    import ast
    import glob
    root = os.path.join(os.path.dirname(__file__), "..", "brigadeos")
    out = []

    def consts(v):
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            return [v.value]
        if isinstance(v, ast.IfExp):
            return consts(v.body) + consts(v.orelse)
        return []

    for f in sorted(glob.glob(os.path.join(root, "ui*.py"))):
        tree = ast.parse(open(f, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
                if name in ("Button", "Checkbutton", "Radiobutton"):
                    for kw in node.keywords:
                        if kw.arg == "text":
                            out += [(f, node.lineno, t) for t in consts(kw.value)]
                elif name in ("add_command", "add_checkbutton"):
                    for kw in node.keywords:
                        if kw.arg == "label":
                            out += [(f, node.lineno, t) for t in consts(kw.value)]
                elif name == "title" and node.args:
                    out += [(f, node.lineno, t) for t in consts(node.args[0])]
            if (isinstance(node, ast.For) and isinstance(node.iter, ast.Tuple)
                    and isinstance(node.target, ast.Tuple)):
                # for key, label in (("cost", "Cost Card"), ...): Button(text=label)
                names = [getattr(t, "id", None) for t in node.target.elts]
                idx = None
                for n in ast.walk(node):
                    if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "Button":
                        for kw in n.keywords:
                            if kw.arg == "text" and isinstance(kw.value, ast.Name) \
                                    and kw.value.id in names:
                                idx = names.index(kw.value.id)
                if idx is not None:
                    for el in node.iter.elts:
                        if isinstance(el, ast.Tuple) and len(el.elts) > idx:
                            out += [(f, el.lineno, t) for t in consts(el.elts[idx])]
    return out


class TitleCaseEverywhere(unittest.TestCase):
    def test_every_button_menu_and_window_title_is_title_case(self):
        from brigadeos.labels import title_case
        found = _ui_strings()
        self.assertGreater(len(found), 60)                    # the scan really finds them
        texts_ = {t for _f, _l, t in found}
        for needed in ("Add Ingredient", "Add Uncosted Line", "Add Step", "Add Item",
                       "Back Up Now", "Export SDS List"):
            self.assertIn(needed, texts_)
        bad = [(os.path.basename(f), ln, t) for f, ln, t in found if title_case(t) != t]
        self.assertEqual(bad, [])


@gui
class TitleCaseOnScreen(unittest.TestCase):
    def test_buttons_on_every_screen_and_popup(self):
        from brigadeos.labels import title_case
        from brigadeos import ui, ui_bakers, ui_count, ui_help, ui_recipes, ui_settings
        from brigadeos import ui_yields
        app, db = make_app()
        try:
            i = db.add_item(dict(area="Cold", description="Chicken", unit="kg", price=8,
                                 purchase_weight=1, weight_unit="kg", par=2))
            r = db.add_recipe("Fried chicken", portions=4)
            db.add_costed_line(r, i, 1, "kg")
            db.add_step(r, "Fry it.")
            screens = [(ui.HomeScreen,), (ui.InventoryScreen,), (ui_yields.YieldsScreen,),
                       (ui_bakers.BakersScreen,), (ui_settings.SettingsScreen,),
                       (ui_count.CountScreen,), (ui_count.OrderScreen,),
                       (ui_help.HowToScreen,), (ui_recipes.RecipeListScreen, "recipe"),
                       (ui_recipes.DishScreen, r, "cost"), (ui_recipes.DishScreen, r, "recipe")]
            bad = []
            for spec in screens:
                app.show(*spec)
                app.update()
                for w in _walk_all(app.current):
                    if w.winfo_class() in ("TButton", "TCheckbutton"):
                        t = str(w.cget("text"))
                        if t and title_case(t) != t:
                            bad.append((spec[0].__name__, t))
            ui.ItemDialog(app, "Bar", None, lambda: None)
            app.update()
            for dlg in dialogs(app):
                self.assertEqual(title_case(dlg.title()), dlg.title())
                for w in _walk_all(dlg):
                    if w.winfo_class() in ("TButton", "TCheckbutton"):
                        t = str(w.cget("text"))
                        if t and title_case(t) != t:
                            bad.append(("ItemDialog", t))
                dlg.destroy()
            self.assertEqual(bad, [])
        finally:
            app.destroy()


def _walk_all(w):
    yield w
    for c in w.winfo_children():
        yield from _walk_all(c)


if __name__ == "__main__":
    unittest.main()
