# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.1-beta tester fixes: method steps, can-weight costing, Add item dialog, home menu,
currency, tutorial page. GUI tests are skipped without a display."""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import costing, orders, rules, units  # noqa: E402
from brigadeos.db import Database  # noqa: E402

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:
    HAVE_DISPLAY = False


def beans(db, **kw):
    """The tutorial's green beans: a case of 6 #10 cans at $45, net 3 lb, drained 2 lb."""
    d = dict(area="Dry", description="Green beans", vendor="Custom Foods", unit="cs",
             on_hand=1, pack_count=6, pack_size="#10 cn", price=45, net_weight=3,
             net_weight_unit="lb", drained_weight=2, drained_weight_unit="lb", par=3,
             yield_pct=100)
    d.update(kw)
    return db.add_item(d)


def cost(db, item_id, amount, unit):
    r = db.add_recipe("t")
    lid = db.add_costed_line(r, item_id, amount, unit)
    return costing.line_cost(db, db.get_line(lid))


# ======================================================================
class MethodStepDatabase(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.r = self.db.add_recipe("Dish")
        self.ids = [self.db.add_step(self.r, t) for t in ("one", "two", "three")]

    def order(self):
        return [s["text"] for s in self.db.list_steps(self.r)]

    def test_insert_above_and_below(self):
        self.db.insert_step(self.r, self.ids[1], "above", "1.5")
        self.assertEqual(self.order(), ["one", "1.5", "two", "three"])
        self.db.insert_step(self.r, self.ids[2], "below", "end")
        self.assertEqual(self.order(), ["one", "1.5", "two", "three", "end"])
        self.db.insert_step(self.r, self.ids[0], "above", "start")
        self.assertEqual(self.order()[0], "start")
        self.assertEqual([s["position"] for s in self.db.list_steps(self.r)],
                         [1, 2, 3, 4, 5, 6])

    def test_insert_keeps_temperature_and_time_and_checks_the_text(self):
        i = self.db.insert_step(self.r, self.ids[0], "below", "Roast", 200, "°C", 30, "minutes")
        st = [s for s in self.db.list_steps(self.r) if s["id"] == i][0]
        self.assertEqual((st["temp"], st["time"], st["position"]), (200.0, 30.0, 2))
        with self.assertRaises(ValueError):
            self.db.insert_step(self.r, self.ids[0], "below", "   ")
        self.assertEqual(len(self.db.list_steps(self.r)), 4)       # nothing half-added
        with self.assertRaises(ValueError):
            self.db.insert_step(self.r, 9999, "below", "x")
        with self.assertRaises(ValueError):
            self.db.insert_step(self.r, self.ids[0], "beside", "x")

    def test_move_up_and_down_still_work(self):
        self.db.move("method_steps", self.ids[2], -1)
        self.assertEqual(self.order(), ["one", "three", "two"])
        self.db.move("method_steps", self.ids[0], 1)
        self.assertEqual(self.order(), ["three", "one", "two"])


# ======================================================================
class CanWeightCosting(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.db.set_currency("$")

    def test_case_of_six_cans_is_7_50_a_can_and_3_75_a_pound_drained(self):
        i = beans(self.db)
        for u in ("cn", "ea"):
            c = cost(self.db, i, 1, u)
            self.assertAlmostEqual(c["unit_cost"], 7.50)
            self.assertAlmostEqual(c["total"], 7.50)
        self.assertAlmostEqual(cost(self.db, i, 1, "cs")["total"], 45.00)
        c = cost(self.db, i, 1, "lb")
        self.assertAlmostEqual(c["unit_cost"], 3.75)             # $7.50 / 2 lb drained
        self.assertAlmostEqual(cost(self.db, i, 4, "lb")["total"], 15.00)

    def test_other_weight_units_use_the_same_can_weight(self):
        i = beans(self.db)
        self.assertAlmostEqual(cost(self.db, i, 8, "oz")["total"], 1.875)        # half a lb
        self.assertAlmostEqual(cost(self.db, i, 1, "kg")["total"], 3.75 / 0.45359237)
        self.assertAlmostEqual(cost(self.db, i, 453.59237, "g")["total"], 3.75)
        self.assertAlmostEqual(cost(self.db, i, 2, "lb")["total"], 7.50)         # = one can

    def test_net_weight_is_used_when_there_is_no_drained_weight(self):
        i = beans(self.db, drained_weight=None, drained_weight_unit=None)
        self.assertAlmostEqual(cost(self.db, i, 1, "lb")["unit_cost"], 2.50)     # 7.50 / 3 lb
        self.assertIn("net weight", costing.weight_note(self.db.get_item(i)))
        self.assertIn("no drained weight", costing.weight_note(self.db.get_item(i)))

    def test_drained_weight_wins_and_the_note_says_which_one(self):
        note = costing.weight_note(self.db.get_item(beans(self.db)))
        self.assertIn("drained weight: 2 lb per can", note)
        self.assertNotIn("net weight is used", note)

    def test_can_weight_in_metric_costed_in_us_and_back(self):
        i = beans(self.db, net_weight=2, net_weight_unit="kg", drained_weight=1.5,
                  drained_weight_unit="kg")
        # $7.50 a can, drained 1.5 kg -> $5.00/kg
        self.assertAlmostEqual(cost(self.db, i, 1, "kg")["unit_cost"], 5.00)
        self.assertAlmostEqual(cost(self.db, i, 1, "lb")["unit_cost"], 5.00 * 0.45359237)
        j = beans(self.db, description="B", net_weight=40, net_weight_unit="oz",
                  drained_weight=24, drained_weight_unit="oz")
        self.assertAlmostEqual(cost(self.db, j, 1, "oz")["unit_cost"], 7.50 / 24)
        self.assertAlmostEqual(cost(self.db, j, 100, "g")["total"],
                               7.50 / (24 * 28.349523125) * 100)

    def test_yield_is_still_applied(self):
        i = beans(self.db, yield_pct=50)                          # half is thrown away
        self.assertAlmostEqual(cost(self.db, i, 1, "cn")["total"], 15.00)
        self.assertAlmostEqual(cost(self.db, i, 1, "lb")["unit_cost"], 7.50)

    def test_each_item_with_a_can_weight_and_no_pack_count(self):
        i = self.db.add_item(dict(area="Dry", description="Tuna", unit="ea", price=2,
                                  net_weight=140, net_weight_unit="g"))
        self.assertAlmostEqual(cost(self.db, i, 1, "cn")["total"], 2.00)
        self.assertAlmostEqual(cost(self.db, i, 70, "g")["total"], 1.00)

    def test_weight_without_a_can_weight_explains_what_to_do(self):
        i = beans(self.db, net_weight=None, net_weight_unit=None, drained_weight=None,
                  drained_weight_unit=None)
        with self.assertRaises(costing.CostError) as e:
            cost(self.db, i, 1, "lb")
        self.assertIn("Label Net Weight", str(e.exception))      # 0.3.8 wording
        self.assertAlmostEqual(cost(self.db, i, 1, "cn")["total"], 7.50)   # can still works

    def test_a_weight_item_cannot_be_used_by_the_can(self):
        i = self.db.add_item(dict(area="Dry", description="Flour", unit="kg", price=2,
                                  purchase_weight=1, weight_unit="kg"))
        with self.assertRaises(costing.CostError):
            cost(self.db, i, 1, "cn")

    def test_dish_cost_card_totals_use_the_weight_lines(self):
        i = beans(self.db)
        r = self.db.add_recipe("Beans")
        self.db.add_costed_line(r, i, 1, "cn")           # $7.50
        self.db.add_costed_line(r, i, 1, "lb")            # $3.75
        card = costing.cost_card(self.db, r)
        self.assertAlmostEqual(card["food_total"], 11.25)
        self.assertEqual(card["errors"], [])

    def test_the_old_units_still_cost_exactly_as_before(self):
        i = self.db.add_item(dict(area="Cold", description="Eggs", unit="cs", pack_count=180,
                                  price=54))
        self.assertAlmostEqual(cost(self.db, i, 2, "dz")["total"], 54 / 180 * 24)

    def test_can_is_one_each(self):
        self.assertEqual(units.dimension("cn"), "count")
        self.assertEqual(units.convert(3, "cn", "ea"), 3)
        self.assertEqual(units.convert(2, "cn", "cs", 6), 2 / 6)


# ======================================================================
class CanWeightStorage(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def test_units_are_stored_with_the_weights(self):
        i = beans(self.db, net_weight=3, net_weight_unit="kg", drained_weight=2,
                  drained_weight_unit="oz")
        # 2 oz drained out of 3 kg net is allowed (a very watery can) and is stored as typed
        got = self.db.get_item(i)
        self.assertEqual((got["net_weight"], got["net_weight_unit"]), (3.0, "kg"))
        self.assertEqual((got["drained_weight"], got["drained_weight_unit"]), (2.0, "oz"))

    def test_a_weight_needs_a_unit(self):
        with self.assertRaises(ValueError) as e:
            beans(self.db, net_weight_unit=None)
        self.assertIn("weight", str(e.exception).lower())
        with self.assertRaises(ValueError):
            beans(self.db, drained_weight_unit="gal")

    def test_blank_weight_clears_its_unit(self):
        i = beans(self.db, drained_weight="", drained_weight_unit="lb")
        got = self.db.get_item(i)
        self.assertIsNone(got["drained_weight"])
        self.assertIsNone(got["drained_weight_unit"])

    def test_drained_cannot_be_more_than_net_after_converting(self):
        with self.assertRaises(ValueError) as e:
            beans(self.db, net_weight=3, net_weight_unit="lb", drained_weight=2,
                  drained_weight_unit="kg")             # 2 kg > 3 lb
        self.assertIn("drained weight cannot be more", str(e.exception))
        beans(self.db, net_weight=3, net_weight_unit="lb", drained_weight=1000,
              drained_weight_unit="g")                  # 1000 g < 3 lb: fine

    def test_a_0_3_0_file_gets_the_unit_columns_and_keeps_its_weights_unitless(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        c.execute("""CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, area TEXT NOT NULL,
            description TEXT NOT NULL, vendor TEXT, on_hand REAL NOT NULL DEFAULT 0,
            unit TEXT NOT NULL, pack_count REAL, pack_size TEXT, purchase_weight REAL,
            weight_unit TEXT, price REAL, net_weight REAL, drained_weight REAL, par REAL,
            yield_pct REAL, cost_per REAL, cost_basis TEXT, allergen INTEGER NOT NULL DEFAULT 0,
            vendor_case_amount REAL, vendor_case_unit TEXT, recipe_id INTEGER)""")
        c.execute("INSERT INTO items(area,description,unit,pack_count,price,net_weight,"
                  "drained_weight) VALUES('Dry','Old beans','cs',6,45,3,2)")
        c.execute("PRAGMA user_version=4"); c.commit(); c.close()
        db = Database(path)
        got = db.list_items()[0]
        self.assertEqual((got["net_weight"], got["net_weight_unit"]), (3.0, None))
        self.assertIsNone(costing.can_weight(got))               # nothing guessed
        # saving it again makes the person pick the unit
        with self.assertRaises(ValueError):
            db.update_item(got["id"], got)
        db.update_item(got["id"], dict(got, net_weight_unit="lb", drained_weight_unit="lb"))
        self.assertIsNotNone(costing.can_weight(db.get_item(got["id"])))
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0],
                         __import__("brigadeos.db", fromlist=["x"]).SCHEMA_VERSION)

    def test_a_backup_from_0_3_0_restores_into_the_new_layout(self):
        from brigadeos import backup
        base = tempfile.mkdtemp()
        old = os.path.join(base, "old.db")
        c = sqlite3.connect(old)
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        c.execute("INSERT INTO settings VALUES('currency','$')")
        c.execute("""CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, area TEXT NOT NULL,
            description TEXT NOT NULL, vendor TEXT, on_hand REAL NOT NULL DEFAULT 0,
            unit TEXT NOT NULL, pack_count REAL, pack_size TEXT, purchase_weight REAL,
            weight_unit TEXT, price REAL, net_weight REAL, drained_weight REAL, par REAL,
            yield_pct REAL, cost_per REAL, cost_basis TEXT, allergen INTEGER NOT NULL DEFAULT 0,
            vendor_case_amount REAL, vendor_case_unit TEXT, recipe_id INTEGER)""")
        c.execute("INSERT INTO items(area,description,unit) VALUES('Dry','Flour','kg')")
        c.execute("PRAGMA user_version=4"); c.commit(); c.close()
        db = Database(os.path.join(base, "now.db"))
        db.set_currency("$")
        backup.restore(db, old)
        self.assertEqual(db.list_items()[0]["description"], "Flour")
        db.update_item(db.list_items()[0]["id"], dict(db.list_items()[0], net_weight=1,
                                                      net_weight_unit="kg"))


# ======================================================================
class FriendlyNumberErrors(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def err(self, **kw):
        with self.assertRaises(ValueError) as e:
            beans(self.db, **kw)
        return str(e.exception)

    def test_every_number_box_names_itself_and_gives_an_example(self):
        for key, label in (("pack_count", "Purchased pack"), ("price", "Price"),
                           ("net_weight", "Label net weight"),
                           ("drained_weight", "Drained weight"), ("par", "Par"),
                           ("yield_pct", "Yield %"), ("on_hand", "On hand")):
            msg = self.err(**{key: "abc"})
            self.assertTrue(msg.startswith(label + " must be a number"), msg)
            self.assertIn("like ", msg)
            self.assertIn("'abc'", msg)

    def test_typed_symbols_and_junk_are_refused_not_crashed_on(self):
        for bad in ("45$", "80%", "3 lb", "1,5", "nan", "inf", "--"):
            self.assertIn("must be a number", self.err(price=bad), bad)

    def test_negative_and_zero_cases(self):
        self.assertIn("cannot be negative", self.err(par=-1))
        self.assertIn("Yield %", self.err(yield_pct=0))
        self.assertIn("80", self.err(yield_pct=0))          # tells you to type 80 for 80%
        self.assertIn("Yield %", self.err(yield_pct=150))
        self.assertIn("whole number", self.err(pack_count=1.5))
        self.assertIn("whole number", self.err(pack_count=0))

    def test_blank_boxes_are_fine_and_numbers_with_spaces_are_trimmed(self):
        i = beans(self.db, par="  3 ", yield_pct="", pack_count="6 ")
        got = self.db.get_item(i)
        self.assertEqual((got["par"], got["yield_pct"], got["pack_count"]), (3.0, None, 6.0))


# ======================================================================
class MenuCurrencyAndOrderText(unittest.TestCase):
    def test_home_menu_order_and_the_how_to_page(self):
        self.assertEqual([l for l, _ in rules.MENU],
                         ["Inventory", "Recipe Manager", "Cost Cards", "Menu", "Catering", "Prime Cost & P&L",
                          "Inventory Count", "Order Sheet", "Nutrition", "Recipe Book",
                          "Baker's Percentage", "Settings & Backup", "How to Use BrigadeOS"])
        self.assertTrue(all(b for _, b in rules.MENU))

    def test_currency_can_change_and_nothing_is_converted(self):
        db = Database(":memory:")
        db.set_currency("$")
        i = beans(db)
        r = db.add_recipe("Dish", menu_price=9)
        db.add_costed_line(r, i, 1, "cn")
        before = costing.cost_card(db, r)["food_total"]
        db.set_currency("£")
        db.set_currency("€")
        self.assertEqual(db.currency(), "€")
        self.assertEqual(db.get_item(i)["price"], 45.0)
        self.assertEqual(costing.cost_card(db, r)["food_total"], before)
        self.assertEqual(db.get_recipe(r)["menu_price"], 9.0)
        with self.assertRaises(ValueError):
            db.set_currency("¥")
        self.assertEqual(db.currency(), "€")

    def test_green_beans_example_orders_two_cases(self):
        db = Database(":memory:")
        beans(db)                                    # par 3 cs, 1 on hand
        (vendor, lines), = orders.order_lines(db)
        self.assertEqual(vendor, "Custom Foods")
        self.assertEqual((lines[0]["qty"], lines[0]["qty_text"]), (2, "2 cs"))

    def test_case_is_pluralised_only_when_it_should_be(self):
        self.assertEqual(rules.unit_label(1, "cs"), "cs")
        self.assertEqual(rules.unit_label(2, "cs"), "cs")      # 0.3.14: 2 cs
        self.assertEqual(rules.unit_label(0.5, "cs"), "cs")
        self.assertEqual(rules.unit_label(2, "lb"), "lb")
        db = Database(":memory:")
        beans(db, par=2, on_hand=1)
        self.assertEqual(orders.order_lines(db)[0][1][0]["qty_text"], "1 cs")

    def test_par_1_with_1_on_hand_is_not_on_the_order_sheet(self):
        """What testing hit: a par of 1 is only ordered when on hand drops BELOW it."""
        db = Database(":memory:")
        i = beans(db, par=1, on_hand=1)
        self.assertEqual(orders.order_lines(db), [])
        db.set_on_hand(i, 0)
        self.assertEqual(orders.order_lines(db)[0][1][0]["qty_text"], "1 cs")

    def test_the_empty_order_pdf_explains_itself(self):
        from brigadeos import pdf
        db = Database(":memory:")
        beans(db, par=1, on_hand=1)
        path = os.path.join(tempfile.mkdtemp(), "o.pdf")
        pdf.order_sheet_pdf(db, path)
        self.assertIn(b"has a par and", open(path, "rb").read())


# ======================================================================
class TutorialAssets(unittest.TestCase):
    def test_the_picture_is_bundled_and_is_a_real_png(self):
        from brigadeos import ui_help
        self.assertTrue(os.path.isfile(ui_help.EXAMPLE_IMAGE))
        data = open(ui_help.EXAMPLE_IMAGE, "rb").read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w = int.from_bytes(data[16:20], "big")
        h = int.from_bytes(data[20:24], "big")
        self.assertGreater(w, 400)
        self.assertGreater(h, 300)

    def test_the_edit_item_picture_is_bundled_and_fits_the_help_page(self):
        from brigadeos import ui_help
        self.assertTrue(os.path.isfile(ui_help.EDIT_ITEM_IMAGE))
        data = open(ui_help.EDIT_ITEM_IMAGE, "rb").read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w = int.from_bytes(data[16:20], "big")
        h = int.from_bytes(data[20:24], "big")
        self.assertGreaterEqual(w, 560)
        self.assertLessEqual(w, 620)
        self.assertGreater(h, 200)

    def test_the_page_text_covers_what_was_asked(self):
        from brigadeos import ui_help
        names = [n for n, _ in ui_help.SETUP]
        # 0.3.9: Recipe Manager first, then Cost Cards (the new Home menu order)
        self.assertEqual(names, ["Settings & Backup", "Inventory", "Recipe Manager",
                                 "Cost Cards", "Menu", "Inventory Count", "Order Sheet", "Backup"])
        text = " ".join(t for _, t in ui_help.SETUP) + " ".join(
            a + b for a, b in ui_help.RULES)
        self.assertIn("Par is in the item's unit", text)
        self.assertIn("only items below par", text)
        self.assertIn("80 for 80%", text)
        fields = {f: t for f, t, _ in ui_help.FIELD_NOTES}
        self.assertIn("Bought as", fields)
        self.assertIn("6", fields["Bought as"])
        self.assertIn("3", fields["Label net weight"])
        self.assertIn("2", fields["Drained weight"])
        self.assertEqual(fields["Yield %"], "100")
        self.assertTrue(fields["Par"].startswith("3"))
        math = " ".join(ui_help.EXAMPLE_MATH)
        self.assertIn("$7.50 a can", math)
        self.assertIn("$3.75 per lb", math)
        self.assertIn("2 cs", math)

    def test_the_images_and_assets_folder_ship_in_the_package(self):
        here = os.path.join(os.path.dirname(__file__), "..", "brigadeos", "assets")
        self.assertIn("add-item-green-beans.png", os.listdir(here))
        self.assertIn("help_edit_item.png", os.listdir(here))


# ======================================================================
def make_app(size="1024x768+0+0"):
    from brigadeos import ui_common
    from brigadeos.ui import App
    ui_common.HEADLESS_DIALOGS = True
    ui_common.CONFIRM_ANSWER = True
    ui_common.CONFIRM_LOG.clear()
    db = Database(":memory:")
    db.set_currency("$")
    app = App(db)
    import time
    for _ in range(300):                       # let start-up show the home screen
        app.update()
        if app.current is not None:
            break
        time.sleep(0.01)
    if size:
        app.geometry(size)
    app.update()
    return app, db


def dialogs(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]


def texts(widget):
    out = []

    def walk(w):
        try:
            t = w.cget("text")
            if t:
                out.append(str(t))
        except Exception:
            pass
        for c in w.winfo_children():
            walk(c)
    walk(widget)
    return out


def fully_visible(app, widget):
    """The widget is on screen and inside the app window, not cut off at an edge."""
    app.update()
    if not widget.winfo_ismapped():
        return False
    x, y, w, h = (widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width(),
                  widget.winfo_height())
    ax, ay, aw, ah = app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()
    return w > 1 and h > 1 and x >= ax and y >= ay and x + w <= ax + aw and y + h <= ay + ah


def fully_visible_in_dialog(app, dialog, widget):
    """A separate dialog can be placed anywhere by the window manager. Check its own
    bounds and every parent inside it, and still require the dialog to fit the main
    window's size (normally 1024x768), wherever the window manager puts it."""
    import time
    end = time.monotonic() + 2.0
    while True:
        app.update()
        if (dialog.winfo_viewable() and widget.winfo_viewable()) or time.monotonic() >= end:
            break
        time.sleep(0.02)
    if dialog.winfo_width() > app.winfo_width() or dialog.winfo_height() > app.winfo_height():
        return False
    if not fully_visible(dialog, widget) or not widget.winfo_viewable():
        return False
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    right, bottom = x + widget.winfo_width(), y + widget.winfo_height()
    parent = widget.master
    while parent is not None and parent is not dialog:
        px, py = parent.winfo_rootx(), parent.winfo_rooty()
        if (x < px or y < py or right > px + parent.winfo_width()
                or bottom > py + parent.winfo_height()):
            return False
        parent = parent.master
    return parent is dialog


def dish(db, steps=3):
    i = beans(db)
    r = db.add_recipe("Beans", portions=4)
    db.add_costed_line(r, i, 1, "cn")
    for n in range(steps):
        db.add_step(r, f"Step {n + 1}: " + "stir it well and keep it moving " * 3, 100 + n,
                    "°C", 5, "minutes")
    return r


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class StepDialogsAndLayout(unittest.TestCase):
    def open_dish(self, steps=3, view="recipe", size="1024x768+0+0"):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app(size)
        r = dish(db, steps)
        app.show(DishScreen, r, view)
        app.update()
        return app, db, r, app.current

    def test_window_size_fits_a_1024x768_screen(self):
        from brigadeos.ui import App
        self.assertEqual(App.fit_size(1920, 1200), (1200, 760))
        w, h = App.fit_size(1024, 768)
        self.assertTrue(w <= 1004 and h <= 678)
        w, h = App.fit_size(800, 600)
        self.assertTrue(w <= 800 and h <= 600)

    def test_cancel_closes_without_checking_anything(self):
        from tkinter import messagebox
        app, db, r, scr = self.open_dish()
        with mock.patch.object(messagebox, "showerror") as err:
            scr.add_step(); app.update()
            (dlg,) = dialogs(app)
            dlg.cancel_btn.invoke(); app.update()                  # empty text: no 'Type the step.'
            self.assertEqual(dialogs(app), [])
            sid = db.list_steps(r)[0]["id"]
            scr.steps.selection_set(str(sid)); scr.edit_step(); app.update()
            (dlg,) = dialogs(app)
            dlg.text.delete("1.0", "end")                          # blank it, then Cancel
            dlg.cancel_btn.invoke(); app.update()
            self.assertEqual(dialogs(app), [])
            scr.insert_step("below"); app.update()
            (dlg,) = dialogs(app)
            dlg.cancel_btn.invoke(); app.update()
            self.assertEqual(dialogs(app), [])
            err.assert_not_called()
        self.assertEqual([s["text"][:6] for s in db.list_steps(r)],
                         ["Step 1", "Step 2", "Step 3"])           # nothing changed
        app.destroy()

    def test_escape_and_the_window_close_button_also_just_close(self):
        from tkinter import messagebox
        app, db, r, scr = self.open_dish()
        with mock.patch.object(messagebox, "showerror") as err:
            scr.add_step(); app.update()
            (dlg,) = dialogs(app)
            dlg.event_generate("<Escape>"); app.update()
            self.assertEqual(dialogs(app), [])
            scr.add_step(); app.update()
            (dlg,) = dialogs(app)
            dlg.protocol("WM_DELETE_WINDOW")                       # handler is set
            dlg.tk.call(dlg.protocol("WM_DELETE_WINDOW"))
            app.update()
            self.assertEqual(dialogs(app), [])
            err.assert_not_called()
        app.destroy()

    def test_save_still_checks_that_a_step_was_typed(self):
        from tkinter import messagebox
        app, db, r, scr = self.open_dish()
        with mock.patch.object(messagebox, "showerror") as err:
            scr.add_step(); app.update()
            (dlg,) = dialogs(app)
            dlg.save_btn.invoke(); app.update()
            err.assert_called_once()
            self.assertIn("Type the step", err.call_args[0][1])
            self.assertEqual(len(dialogs(app)), 1)                 # stays open to fix it
            dlg.text.insert("1.0", "Plate it")
            dlg.save_btn.invoke(); app.update()
            self.assertEqual(dialogs(app), [])
        self.assertEqual(db.list_steps(r)[-1]["text"], "Plate it")
        self.assertEqual(scr.steps.selection(), (str(db.list_steps(r)[-1]["id"]),))
        app.destroy()

    def test_add_step_stays_visible_at_1024x768_even_after_adding_steps(self):
        for view in ("recipe", "cost"):
            app, db, r, scr = self.open_dish(steps=1, view=view)
            if view == "recipe":
                for n in range(8):                                 # a long, wrapped method
                    scr.add_step(); app.update()
                    (dlg,) = dialogs(app)
                    dlg.text.insert("1.0", f"Long step number {n}: " + "mix and fold gently " * 8)
                    dlg.save_btn.invoke(); app.update()
                self.assertEqual(len(db.list_steps(r)), 9)
                self.assertFalse(hasattr(scr, "add_step_top"))     # 0.3.8: top one removed
                for btn in scr.step_buttons.values():
                    self.assertTrue(fully_visible(app, btn), btn.cget("text"))
            else:
                for n in range(12):
                    db.add_costed_line(r, db.list_items()[0]["id"], 1, "cn")
                scr.refresh(); app.update()
            for w in scr.winfo_children():
                pass
            # every button on the screen is on screen
            def buttons(w):
                for c in w.winfo_children():
                    if c.winfo_class() == "TButton":
                        yield c
                    yield from buttons(c)
            for b in buttons(scr):
                self.assertTrue(fully_visible(app, b), f"{view}: {b.cget('text')}")
            app.destroy()

    def test_add_step_still_visible_at_a_smaller_window(self):
        app, db, r, scr = self.open_dish(steps=6, size="900x600+0+0")
        for btn in scr.step_buttons.values():
            self.assertTrue(fully_visible(app, btn), btn.cget("text"))
        app.destroy()

    def test_double_click_a_step_opens_it_for_editing_and_empty_space_does_nothing(self):
        app, db, r, scr = self.open_dish()
        ids = scr.steps.get_children()
        self.assertTrue(scr.steps.bind("<Double-1>"))           # double-click is wired up
        x, y, w, h = scr.steps.bbox(ids[1])
        ev = mock.Mock(x=x + 40, y=y + h // 2)                  # what Tk hands the handler
        scr.dbl_step(ev)
        app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.title(), "Edit Step")
        self.assertIn("Step 2", dlg.text.get("1.0", "end"))
        dlg.text.delete("1.0", "end"); dlg.text.insert("1.0", "Changed step two")
        dlg.save_btn.invoke(); app.update()
        self.assertEqual(db.list_steps(r)[1]["text"], "Changed step two")
        # empty space below the rows: nothing opens, no 'click a line first' box
        from tkinter import messagebox
        with mock.patch.object(messagebox, "showinfo") as info:
            scr.dbl_step(mock.Mock(x=5, y=scr.steps.winfo_height() - 2))
            app.update()
            info.assert_not_called()
        self.assertEqual(dialogs(app), [])
        app.destroy()

    def test_right_click_menu_has_the_six_actions_in_order(self):
        app, db, r, scr = self.open_dish()
        ids = list(scr.steps.get_children())
        menu = scr.build_step_menu(ids[1])
        labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
                  if menu.type(i) == "command"]
        self.assertEqual(labels, ["Edit", "Delete", "Insert Step Above", "Insert Step Below",
                                  "Move Up", "Move Down"])
        first = scr.build_step_menu(ids[0])
        self.assertEqual(first.entrycget(first.index("Move Up"), "state"), "disabled")
        self.assertEqual(first.entrycget(first.index("Move Down"), "state"), "normal")
        last = scr.build_step_menu(ids[-1])
        self.assertEqual(last.entrycget(last.index("Move Down"), "state"), "disabled")
        blank = scr.build_step_menu("")
        self.assertEqual(blank.entrycget(0, "label"), "Add Step")
        app.destroy()

    def test_a_real_right_click_selects_the_row_and_opens_the_menu(self):
        app, db, r, scr = self.open_dish()
        ids = list(scr.steps.get_children())
        x, y, w, h = scr.steps.bbox(ids[2])
        with mock.patch.object(tkinter.Menu, "tk_popup") as popup:
            scr.steps.event_generate("<Button-3>", x=x + 30, y=y + h // 2)
            app.update()
            popup.assert_called_once()
        self.assertEqual(scr.steps.selection(), (ids[2],))
        self.assertEqual(scr.steps._popup.entrycget(0, "label"), "Edit")
        app.destroy()

    def test_menu_actions_edit_delete_insert_and_move(self):
        app, db, r, scr = self.open_dish()
        ids = list(scr.steps.get_children())
        sid = int(ids[1])
        scr.steps.selection_set(ids[1])
        menu = scr.build_step_menu(ids[1])
        menu.invoke(menu.index("Edit")); app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.title(), "Edit Step")
        dlg.cancel_btn.invoke(); app.update()
        menu.invoke(menu.index("Insert Step Above")); app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.title(), "Insert Step Above")
        dlg.text.insert("1.0", "NEW above two")
        dlg.save_btn.invoke(); app.update()
        self.assertEqual([s["text"][:6] for s in db.list_steps(r)],
                         ["Step 1", "NEW ab", "Step 2", "Step 3"])
        scr.steps.selection_set(str(sid))
        menu.invoke(menu.index("Insert Step Below")); app.update()
        (dlg,) = dialogs(app)
        dlg.text.insert("1.0", "NEW below two")
        dlg.save_btn.invoke(); app.update()
        self.assertEqual([s["text"][:6] for s in db.list_steps(r)],
                         ["Step 1", "NEW ab", "Step 2", "NEW be", "Step 3"])
        scr.steps.selection_set(str(sid))
        menu.invoke(menu.index("Move Up")); app.update()
        self.assertEqual([s["text"][:6] for s in db.list_steps(r)][:3],
                         ["Step 1", "Step 2", "NEW ab"])
        menu.invoke(menu.index("Move Down")); app.update()
        self.assertEqual([s["text"][:6] for s in db.list_steps(r)][:3],
                         ["Step 1", "NEW ab", "Step 2"])
        menu.invoke(menu.index("Delete")); app.update()
        self.assertEqual(len(db.list_steps(r)), 4)
        self.assertNotIn(sid, [s["id"] for s in db.list_steps(r)])
        app.destroy()

    def test_delete_asks_first_and_no_keeps_the_step(self):
        from brigadeos import ui_common
        app, db, r, scr = self.open_dish()
        ui_common.CONFIRM_ANSWER = False
        scr.steps.selection_set(scr.steps.get_children()[0])
        scr.remove_step()
        self.assertEqual(len(db.list_steps(r)), 3)
        ui_common.CONFIRM_ANSWER = True
        app.destroy()


# ======================================================================
@unittest.skipUnless(HAVE_DISPLAY, "no display")
class IngredientUnitList(unittest.TestCase):
    def open_dialog(self, item_id):
        from brigadeos.ui_recipes import DishScreen
        app, db = make_app()
        self.item = item_id(db)
        r = db.add_recipe("Dish")
        app.show(DishScreen, r, "cost")
        app.current.add_costed(); app.update()
        (dlg,) = dialogs(app)
        item = db.get_item(self.item)
        dlg.item_var.set([l for l in dlg.labels if l.startswith(item["description"])][0])
        dlg.on_item()
        return app, db, r, dlg

    def test_green_beans_offer_each_can_dozen_case_and_the_weights(self):
        app, db, r, dlg = self.open_dialog(beans)
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertIn("ea", list(dlg.unit_cb.cget("values")))
        self.assertIn("drained weight: 2 lb per can", dlg.weight_note.cget("text"))
        dlg.amount.set("2"); dlg.unit.set("lb"); dlg.update_preview()
        self.assertIn("2 lb", dlg.preview.cget("text"))
        self.assertIn("$3.75/lb", dlg.preview.cget("text"))
        self.assertIn("$7.50", dlg.preview.cget("text"))
        dlg.save(); app.update()
        self.assertEqual([(l["amount"], l["unit"]) for l in db.list_lines(r)], [(2.0, "lb")])
        self.assertAlmostEqual(costing.cost_card(db, r)["food_total"], 7.50)
        app.destroy()

    def test_net_weight_note_when_there_is_no_drained_weight(self):
        app, db, r, dlg = self.open_dialog(
            lambda db: beans(db, drained_weight=None, drained_weight_unit=None))
        self.assertIn("net weight", dlg.weight_note.cget("text"))
        dlg.amount.set("1"); dlg.unit.set("lb"); dlg.update_preview()
        self.assertIn("$2.50/lb", dlg.preview.cget("text"))
        app.destroy()

    def test_without_a_can_weight_the_list_is_the_old_one(self):
        app, db, r, dlg = self.open_dialog(
            lambda db: beans(db, net_weight=None, net_weight_unit=None, drained_weight=None,
                             drained_weight_unit=None))
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.weight_note.cget("text"), "")
        app.destroy()

    def test_a_weight_item_does_not_get_can_or_weights_from_a_can(self):
        app, db, r, dlg = self.open_dialog(lambda db: db.add_item(dict(
            area="Dry", description="Flour", unit="kg", price=2, purchase_weight=1,
            weight_unit="kg", net_weight=3, net_weight_unit="lb")))
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        self.assertEqual(dlg.weight_note.cget("text"), "")
        app.destroy()

    def test_each_item_with_a_weight_offers_each_can_dozen_and_weights(self):
        app, db, r, dlg = self.open_dialog(lambda db: db.add_item(dict(
            area="Dry", description="Tuna", unit="ea", price=2, net_weight=140,
            net_weight_unit="g")))
        self.assertEqual(list(dlg.unit_cb.cget("values")), list(units.MASTER_UNITS))
        app.destroy()


# ======================================================================
@unittest.skipUnless(HAVE_DISPLAY, "no display")
class AddItemDialog(unittest.TestCase):
    def open_add(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        app.show(InventoryScreen)
        app.current.add(); app.update()
        (dlg,) = dialogs(app)
        return app, db, dlg

    def fill(self, dlg, **kw):
        base = dict(description="Green beans", on_hand="1", unit="cs", vendor="Custom Foods",
                    pack_count="6", pack_size="#10 cn", price="45.00", net_weight="3",
                    net_weight_unit="lb", drained_weight="2", drained_weight_unit="lb",
                    par="3", yield_pct="100")
        base.update(kw)
        for k, v in base.items():
            dlg.v[k].set(v)

    def test_hints_and_unit_boxes_are_there(self):
        app, db, dlg = self.open_add()
        t = texts(dlg)
        for hint in ("Bought As", "type 80 for 80%", "whole packs"):
            self.assertTrue(any(hint in x for x in t), hint)
        combos = [w for w in dlg.winfo_children()[0].winfo_children()]
        def walk(w):
            for c in w.winfo_children():
                yield c
                yield from walk(c)
        # 0.3.8: On Hand, Purchase Weight or Volume and Vendor Sells By use the one
        # standard list; the label net and drained weights take weights only
        std = [c for c in walk(dlg) if c.winfo_class() == "TCombobox"
               and tuple(c.cget("values")) == tuple(units.STANDARD_UNITS)]
        self.assertEqual(len(std), 2)        # 0.3.14: On Hand, Unit Size
        vals = [tuple(c.cget("values")) for c in walk(dlg) if c.winfo_class() == "TCombobox"]
        self.assertIn(tuple(units.PACK_UNITS), vals)                # Purchased Pack
        self.assertIn(tuple([""] + units.CASE_CT_UNITS), vals)      # Case Ct
        self.assertEqual(len([c for c in walk(dlg) if c.winfo_class() == "TCombobox" and
                              tuple(c.cget("values")) == tuple(units.WEIGHT_UNITS)]), 2)
        app.destroy()

    def test_par_shows_the_items_unit_and_follows_it(self):
        app, db, dlg = self.open_add()
        dlg.v["unit"].set("cs"); app.update()
        self.assertIn("cs", dlg.par_unit.cget("text"))
        self.assertIn("item's unit", dlg.par_unit.cget("text"))
        dlg.v["unit"].set("lb"); app.update()
        self.assertTrue(dlg.par_unit.cget("text").startswith("lb"))
        app.destroy()

    def test_the_green_bean_example_saves_with_its_units(self):
        app, db, dlg = self.open_add()
        self.fill(dlg)
        dlg.save(); app.update()
        (item,) = db.list_items()
        self.assertEqual((item["pack_count"], item["pack_size"], item["price"]),
                         (6.0, "#10 cn", 45.0))
        self.assertEqual((item["net_weight"], item["net_weight_unit"]), (3.0, "lb"))
        self.assertEqual((item["drained_weight"], item["drained_weight_unit"]), (2.0, "lb"))
        self.assertEqual((item["par"], item["yield_pct"], item["unit"]), (3.0, 100.0, "cs"))
        self.assertEqual(dialogs(app), [])
        app.destroy()

    def test_non_numbers_give_a_friendly_message_and_keep_the_box_open(self):
        from tkinter import messagebox
        app, db, dlg = self.open_add()
        for key, label in (("pack_count", "Purchased pack"), ("net_weight", "Label net weight"),
                           ("drained_weight", "Drained weight"), ("par", "Par"),
                           ("yield_pct", "Yield %"), ("price", "Price")):
            self.fill(dlg)
            dlg.v[key].set("lots")
            with mock.patch.object(messagebox, "showerror") as err:
                dlg.save()
            err.assert_called_once()
            msg = err.call_args[0][1]
            self.assertTrue(msg.startswith(label + " must be a number"), msg)
        self.assertEqual(db.list_items(), [])
        self.assertEqual(len(dialogs(app)), 1)
        app.destroy()

    def test_a_weight_with_no_unit_is_asked_for_not_guessed(self):
        from tkinter import messagebox
        app, db, dlg = self.open_add()
        self.fill(dlg, net_weight_unit="")
        with mock.patch.object(messagebox, "showerror") as err:
            dlg.save()
        self.assertTrue("unit" in err.call_args[0][1].lower() or "weight" in err.call_args[0][1].lower())
        app.destroy()

    def test_editing_an_old_item_with_a_weight_but_no_unit_shows_a_blank_unit(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        i = db.add_item(dict(area="Dry", description="Old", unit="cs", pack_count=6,
                             price=45))
        db.conn.execute("UPDATE items SET net_weight=3 WHERE id=?", (i,))
        db.conn.commit()
        app.show(InventoryScreen)
        from brigadeos.ui import ItemDialog
        ItemDialog(app, "Dry", db.get_item(i), lambda: None); app.update()
        (dlg,) = dialogs(app)
        self.assertEqual(dlg.v["net_weight_unit"].get(), "")
        app.destroy()


# ======================================================================
@unittest.skipUnless(HAVE_DISPLAY, "no display")
class SettingsCurrencyAndHome(unittest.TestCase):
    def test_changing_currency_asks_with_a_clear_warning_and_saves_on_yes(self):
        from brigadeos import ui_common
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        app.show(SettingsScreen)
        scr = app.current
        self.assertEqual(scr.cur_var.get(), "$  USD  US dollar")     # 0.3.9: sign and code
        scr.cur_var.set("£"); scr.change_currency(); app.update()
        title, msg = ui_common.CONFIRM_LOG[-1]
        self.assertIn("NOT converted", msg)
        self.assertIn("re-enter", msg)
        self.assertIn("$", msg); self.assertIn("£", msg)
        self.assertEqual(db.currency(), "£")
        self.assertIn("re-enter", scr.status.cget("text"))
        app.destroy()

    def test_saying_no_leaves_the_currency_and_the_box_alone(self):
        from brigadeos import ui_common
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        app.show(SettingsScreen)
        scr = app.current
        ui_common.CONFIRM_ANSWER = False
        scr.cur_var.set("€"); scr.change_currency(); app.update()
        self.assertEqual(db.currency(), "$")
        self.assertEqual(scr.cur_var.get(), "$  USD  US dollar")
        ui_common.CONFIRM_ANSWER = True
        before = len(ui_common.CONFIRM_LOG)
        scr.cur_var.set("$"); scr.change_currency()           # same currency: no question
        self.assertEqual(len(ui_common.CONFIRM_LOG), before)
        app.destroy()

    def test_the_word_locked_is_gone_from_settings_and_first_run_setup(self):
        from brigadeos.ui import SetupDialog
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        app.show(SettingsScreen)
        self.assertFalse(any("locked" in t.lower() for t in texts(app.current)))
        with mock.patch.object(SetupDialog, "__init__", lambda self, app: None):
            pass
        import inspect
        from brigadeos import ui
        self.assertNotIn("locked", inspect.getsource(ui.SetupDialog).lower())
        app.destroy()

    def test_first_run_setup_saves_the_currency(self):
        from brigadeos import ui_common
        from brigadeos.ui import App, SetupDialog
        ui_common.HEADLESS_DIALOGS = True
        db = Database(":memory:")
        app = App.__new__(App)                                  # keep start() out of the way
        tkinter.Tk.__init__(app)
        app.db = db
        dlg = SetupDialog.__new__(SetupDialog)
        tkinter.Toplevel.__init__(dlg, app)
        dlg.app = app
        dlg.cur = tkinter.StringVar(value="€")
        dlg.name = tkinter.StringVar(value="Cafe")
        dlg.save()
        self.assertEqual(db.currency(), "€")
        self.assertEqual(db.restaurant_name(), "Cafe")
        app.destroy()

    def test_home_menu_buttons_are_in_the_new_order_and_the_how_to_opens(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HomeScreen)
        buttons = list(app.current.menu_buttons)
        self.assertEqual([b.cget("text") for b in buttons],
                         ["Inventory", "Recipe Manager", "Cost Cards", "Menu", "Catering", "Prime Cost & P&L",
                          "Inventory Count", "Order Sheet", "Nutrition", "Recipe Book",
                          "Baker's Percentage", "Settings & Backup", "How to Use BrigadeOS"])
        buttons[-1].invoke(); app.update()
        self.assertIsInstance(app.current, HowToScreen)
        app.destroy()

    def test_the_whole_home_menu_fits_a_1024x768_window(self):
        from brigadeos.ui import HomeScreen
        app, db = make_app()
        app.show(HomeScreen); app.update()
        for w in app.current.winfo_children()[0].winfo_children():
            self.assertTrue(fully_visible(app, w), w.winfo_class())
        app.destroy()

    def test_the_version_is_shown(self):
        from brigadeos import __version__
        from brigadeos.ui import HomeScreen
        app, db = make_app()
        self.assertTrue(__version__.endswith("-beta") and __version__.startswith("0.3."))
        self.assertIn(__version__, app.title())
        app.show(HomeScreen)
        self.assertTrue(any(__version__ in t for t in texts(app.current)))
        app.destroy()


# ======================================================================
@unittest.skipUnless(HAVE_DISPLAY, "no display")
class EveryScreenFits1024x768(unittest.TestCase):
    """A typical screen is about 1024 wide: no button may be cut off or pushed off the window."""

    def buttons(self, w):
        for c in w.winfo_children():
            if c.winfo_class() in ("TButton", "TCombobox"):
                yield c
            yield from self.buttons(c)

    def test_every_button_on_every_main_screen_is_fully_visible(self):
        from brigadeos.ui import HomeScreen, InventoryScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_recipes import DishScreen, RecipeListScreen
        from brigadeos.ui_settings import SettingsScreen
        from brigadeos.ui_menu import MenuScreen
        app, db = make_app()
        r = dish(db, steps=4)
        screens = [(HomeScreen,), (InventoryScreen,), (CountScreen,), (OrderScreen,),
                   (SettingsScreen,), (RecipeListScreen, "recipe"), (RecipeListScreen, "cost"),
                   (DishScreen, r, "cost"), (DishScreen, r, "recipe"), (MenuScreen,)]
        for spec in screens:
            app.show(*spec)
            app.update()
            for b in self.buttons(app.current):
                if b.winfo_ismapped():
                    self.assertTrue(fully_visible(app, b),
                                    f"{spec[0].__name__}: {b.winfo_class()} {b.cget('text') if b.winfo_class() == 'TButton' else ''}")
        app.destroy()

    def test_the_item_dialog_fits_a_768_high_screen(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        app.show(InventoryScreen)
        app.current.add(); app.update()
        (dlg,) = dialogs(app)
        dlg.update_idletasks()
        self.assertLess(dlg.winfo_reqheight(), 700)
        self.assertLess(dlg.winfo_reqwidth(), 1000)
        app.destroy()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class TutorialPage(unittest.TestCase):
    def test_the_page_builds_loads_its_picture_and_has_the_content(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        scr = app.current
        self.assertIsNotNone(scr.image)
        self.assertGreater(scr.image.width(), 400)               # the bundled picture loaded
        self.assertIsNotNone(scr.edit_item_image)
        self.assertGreaterEqual(scr.edit_item_image.width(), 560)
        self.assertLessEqual(scr.edit_item_image.width(), 620)
        self.assertIsNotNone(scr.edit_item_text)
        self.assertIs(scr.edit_item_text.image, scr.edit_item_image)
        self.assertTrue(scr.edit_item_text.dump("1.0", "end", image=True))
        t = " ".join(texts(scr))
        for needle in ("How to Use BrigadeOS", "Set it up in this order", "Settings & Backup",
                       "Order Sheet", "Backup", "Par is in the item's unit",
                       "Order Sheet shows only items below par", "80 for 80%",
                       "green beans", "Custom Foods", "Bought as", "$7.50 a can",
                       "$3.75 per lb", "2 cs", "Drained weight",
                       "Inventory and the Edit Item box",
                       "Order Sheet orders whole packs",
                       "Recipes ›", "Inventory ›", "‹ Recipes",
                       "Prep / Sub-Recipe (Not Sold Directly)",
                       "Deleting items does not delete your recipes"):
            self.assertIn(needle, t, needle)
        self.assertNotIn("(example picture missing)", t)
        self.assertNotIn("(Edit Item picture missing)", t)
        app.destroy()

    def test_home_button_returns_and_the_page_scrolls(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        scr = app.current
        self.assertGreater(scr.canvas.bbox("all")[3], scr.canvas.winfo_height())   # long page
        scr.canvas.yview_moveto(1.0); app.update()
        self.assertGreater(scr.canvas.yview()[0], 0)
        app.show(HomeScreen)
        self.assertIsInstance(app.current, HomeScreen)
        app.destroy()


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class OrderSheetEmptyMessage(unittest.TestCase):
    def test_it_says_why_the_sheet_is_empty(self):
        from brigadeos.ui_count import OrderScreen
        app, db = make_app()
        app.show(OrderScreen)
        self.assertIn("Add items", app.current.empty_message())
        beans(db, par=None)
        self.assertIn("none of your items has a par", app.current.empty_message())
        i = beans(db, description="Beans 2", par=1, on_hand=1)
        app.show(OrderScreen)
        msg = app.current.empty_message()
        self.assertIn("a par and none is below it", msg)
        self.assertIn("LESS than its par", msg)
        row = app.current.tree.item(app.current.tree.get_children()[0], "values")[0]
        self.assertIn("LESS than its par", row)
        db.set_on_hand(i, 0)
        app.show(OrderScreen)
        vals = [app.current.tree.item(r, "values") for r in app.current.tree.get_children()]
        self.assertEqual(vals[1][1:], ("1 cs", "1 cs"))      # par "1 cs", order "1 cs"
        app.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
