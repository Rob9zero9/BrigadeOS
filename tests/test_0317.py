"""0.3.17-beta: Catering (Event | Cost Card | Checklist), the quote PDF and the packing
checklist. The Local Rotary test event that was signed off on must come out exactly."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import __version__, catering, pdf, rules  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import fully_visible, make_app  # noqa: E402
from test_032 import _walk  # noqa: E402
from test_0314 import gui_class  # noqa: E402


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True,
                          text=True).stdout


def recipe(db, name, food_total, portions, q=8.0):
    """A recipe whose Food Total is exactly food_total (one costed line)."""
    it = db.add_item(dict(area="Dry", description=f"{name} ingredients", unit="ea",
                          price=food_total))
    r = db.add_recipe(name, portions=portions, q_factor_pct=q)
    db.add_costed_line(r, it, 1, "ea")
    return r


def rotary(db, recipe_q=8.0):
    """Local Rotary, Dec 8 2026: 63 PAX, Q 8%, food cost 32%, buffer 1%, USD, step $0.50."""
    L = catering.new_line
    ev = catering.new_event("$")
    ev.update(event_name="Local Rotary", customer="Rotary Club", headcount=63, q_pct=8,
              fc_pct=32, buffer_pct=1, step=0.5, deposit=100, tax_pct=0)
    ids = {}
    for name, food, portions in (("Lasagna", 123.78, 50), ("Green beans", 11.90, 58),
                                 ("Corn", 13.05, 50), ("Roll", 3.59, 50),
                                 ("Lemonade", 10.50, 70)):
        ids[name] = recipe(db, name, food, portions, recipe_q)
    ev["lines"] = [L("recipe", ids["Lasagna"]), L("recipe", ids["Green beans"]),
                   L("recipe", ids["Corn"]), L("recipe", ids["Roll"]),
                   L("recipe", ids["Lemonade"], qty=1.5),
                   L("manual", name="Sheet cake", cost=34.0, mode="fixed", qty=2),
                   L("manual", name="Pepsi", cost=0.43, billing="separate")]
    ev["charges"] = [catering.new_charge("Labor", amount=252 + 294),
                     catering.new_charge("Delivery / fuel", amount=20),
                     catering.new_charge("Rentals", amount=0)]
    return ev


def mem():
    db = Database(":memory:")
    db.set_currency("$")
    return db


class RotaryMath(unittest.TestCase):
    def setUp(self):
        self.db = mem()
        self.ev = rotary(self.db)
        self.c = catering.compute(self.db, self.ev)

    def test_pre_q_cost_per_portion(self):
        got = {r["name"]: r["cost"] for r in self.c["rows"]}
        self.assertAlmostEqual(got["Lasagna"], 2.4756, places=6)
        self.assertAlmostEqual(got["Green beans"], 11.90 / 58, places=9)
        self.assertAlmostEqual(round(got["Green beans"], 4), 0.2052)
        self.assertAlmostEqual(got["Corn"], 0.2610, places=6)
        self.assertAlmostEqual(got["Roll"], 0.0718, places=6)
        self.assertAlmostEqual(got["Lemonade"], 0.15, places=6)

    def test_price_per_person_and_totals(self):
        c = self.c
        self.assertAlmostEqual(c["cost_pp"], 4.3180, places=3)       # 4.31794 unrounded
        self.assertAlmostEqual(c["after_q"], 4.6634, places=3)
        self.assertAlmostEqual(c["raw_price"], 14.5733, places=2)
        self.assertEqual(c["price_pp"], 15.00)
        self.assertEqual(c["food_total"], 945.00)
        self.assertAlmostEqual(c["charges"], 566.00)
        self.assertAlmostEqual(c["subtotal"], 1511.00)
        self.assertEqual(c["tax"], 0.0)
        self.assertAlmostEqual(c["total"], 1511.00)
        self.assertAlmostEqual(c["balance"], 1411.00)
        self.assertAlmostEqual(c["multiplier"], 15 / c["cost_pp"])
        self.assertAlmostEqual(c["multiplier"], 3.47, places=2)

    def test_pepsi_suggested_price_and_not_in_total(self):
        pepsi = [r for r in self.c["rows"] if r["name"] == "Pepsi"][0]
        self.assertEqual(pepsi["suggested"], 1.50)           # 0.43 x 1.08 / 0.32 = 1.45
        self.assertEqual(pepsi["price"], 1.50)
        self.assertIsNone(pepsi["per_guest_cost"])
        self.assertAlmostEqual(self.c["subtotal"], 1511.00)  # same as without the Pepsi

    def test_prep_portions_and_batches(self):
        rows = {r["name"]: r for r in self.c["rows"]}
        self.assertEqual(rows["Lasagna"]["make"], 64)        # 63 x 1.01 = 63.63 -> 64
        self.assertAlmostEqual(rows["Lasagna"]["batches"], 1.28)
        self.assertEqual(rows["Lemonade"]["make"], 96)       # 63 x 1.5 x 1.01 = 95.4 -> 96
        self.assertEqual(rows["Sheet cake"]["make"], 2)      # a fixed count: no buffer

    def test_buffer_never_changes_the_bill(self):
        for buf in (0, 1, 10, 25):
            self.ev["buffer_pct"] = buf
            c = catering.compute(self.db, self.ev)
            self.assertEqual(c["price_pp"], 15.0)
            self.assertAlmostEqual(c["balance"], 1411.0)

    def test_no_double_q_from_the_recipe(self):
        """The recipe's own Q-factor is never used: only the event Q is added."""
        db = mem()
        c = catering.compute(db, rotary(db, recipe_q=25.0))
        self.assertAlmostEqual(c["cost_pp"], self.c["cost_pp"], places=9)
        self.assertEqual(c["price_pp"], 15.0)
        # the recipe Cost Card itself is unchanged (still adds its own Q there)
        from brigadeos import costing
        lid = [ln for ln in self.ev["lines"] if ln["type"] == "recipe"][0]["ref_id"]
        card = costing.cost_card(self.db, lid)
        self.assertAlmostEqual(card["portion_cost"], 123.78 * 1.08 / 50)
        self.assertAlmostEqual(catering.recipe_portion_cost_pre_q(self.db, lid)[0], 2.4756)


class Rounding(unittest.TestCase):
    def test_round_up_steps(self):
        self.assertEqual(catering.round_up(14.5733, 0.5), 15.0)
        self.assertEqual(catering.round_up(14.4045, 0.5), 14.5)
        self.assertEqual(catering.round_up(15.0, 0.5), 15.0)     # on a step stays
        self.assertEqual(catering.round_up(14.01, 0.5), 14.5)    # always UP
        self.assertEqual(catering.round_up(3230, 1000), 4000.0)  # won
        self.assertEqual(catering.round_up(4000, 1000), 4000.0)
        self.assertEqual(catering.round_up(1.45125, 0.5), 1.5)

    def test_won_event(self):
        db = Database(":memory:")
        db.set_currency("₩")
        ev = catering.new_event("₩")
        self.assertEqual(ev["step"], 1000.0)
        self.assertEqual(catering.new_event("$")["step"], 0.5)
        ev.update(headcount=10, q_pct=0, fc_pct=100)
        ev["lines"] = [catering.new_line("manual", name="Bibimbap", cost=3230)]
        self.assertEqual(catering.compute(db, ev)["price_pp"], 4000.0)


class ChargesAndSeparate(unittest.TestCase):
    def test_single_line_markup(self):
        self.assertAlmostEqual(catering.charge_amount(
            catering.new_charge("DJ", amount=300, markup_pct=10), 0), 330.0)
        db = mem()
        ev = rotary(db)
        ev["charges"].append(catering.new_charge("DJ", amount=300, markup_pct=10))
        c = catering.compute(db, ev)
        self.assertAlmostEqual(c["subtotal"], 1511 + 330)
        labor = [r for r in c["charge_rows"] if r["name"] == "Labor"][0]
        self.assertAlmostEqual(labor["total"], 546.0)          # markup is on its line only

    def test_percent_charge_is_of_the_subtotal(self):
        db = mem()
        ev = rotary(db)
        ev["charges"].append(catering.new_charge("Service", mode="pct", amount=10))
        c = catering.compute(db, ev)
        self.assertAlmostEqual(c["subtotal"], 1511 * 1.1)

    def test_tax(self):
        db = mem()
        ev = rotary(db)
        ev["tax_pct"] = 5
        c = catering.compute(db, ev)
        self.assertAlmostEqual(c["tax"], 75.55)
        self.assertAlmostEqual(c["balance"], 1511 + 75.55 - 100)

    def test_waived_is_complimentary_and_override(self):
        db = mem()
        ev = rotary(db)
        ev["lines"][-1]["price"] = 0
        row = catering.compute(db, ev)["rows"][-1]
        self.assertTrue(row["waived"])
        path = os.path.join(tempfile.mkdtemp(), "q.pdf")
        pdf.quote_pdf(db, ev, path)
        text = pdf_text(path)
        self.assertIn("Pepsi", text)
        self.assertIn("Complimentary", text)
        ev["lines"][-1]["price"] = 0.5
        row = catering.compute(db, ev)["rows"][-1]
        self.assertFalse(row["waived"])
        self.assertEqual((row["price"], row["suggested"]), (0.5, 1.5))

    def test_inventory_line_cost_per_unit(self):
        db = mem()
        it = db.add_item(dict(area="Bar", description="Pepsi", unit="cs", pack_count=12,
                              price=5.16))
        line = catering.new_line("item", it, unit="ea", billing="separate")
        info = catering.line_info(db, line)
        self.assertEqual(info["name"], "Pepsi")
        self.assertAlmostEqual(info["cost"], 0.43)
        self.assertEqual(catering.suggested_price(info["cost"], 8, 32, 0.5), 1.5)

    def test_deleted_recipe_is_a_problem_not_a_crash(self):
        db = mem()
        ev = rotary(db)
        db.delete_recipe(ev["lines"][1]["ref_id"])
        c = catering.compute(db, ev)
        self.assertTrue(c["problems"])
        self.assertTrue(c["rows"][1]["error"])


class QuoteAndChecklistPdf(unittest.TestCase):
    def test_quote_shows_items_one_price_and_no_costs(self):
        db = mem()
        db.set_restaurant_name("Sample Catering")
        db.set_business_contact("010-1234-5678")
        ev = rotary(db)
        ev.update(client_provides="Client brings centerpieces.", over_under_pct=5,
                  service_style="Buffet", date="2026-12-20", address="City Hall")
        path = os.path.join(tempfile.mkdtemp(), "q.pdf")
        pdf.quote_pdf(db, ev, path)
        text = pdf_text(path)
        for word in ("Sample Catering", "010-1234-5678", "Local Rotary", "Lasagna",
                     "Green beans", "Sheet cake", "$15.00", "63 guests", "$945.00", "Labor",
                     "$546.00", "$1,511.00", "-$100.00", "$1,411.00",
                     "$1.50 per ea, billed on consumption", "CLIENT PROVIDES / NOTES",
                     "Client brings centerpieces.", "±5%", "Buffet"):
            self.assertIn(word, text, word)
        for word in ("2.4756", "Q-factor", "Food cost", "4.3", "32%", "8%", "Rentals"):
            self.assertNotIn(word, text, word)
        self.assertNotIn("per person\n", text.replace("Price per person", ""))

    def test_show_per_item_prices_option(self):
        db = mem()
        ev = rotary(db)
        ev["show_item_prices"] = True
        path = os.path.join(tempfile.mkdtemp(), "q.pdf")
        pdf.quote_pdf(db, ev, path)
        self.assertIn("$8.36 per person", pdf_text(path))     # lasagna 2.4756 x 1.08 / .32

    def test_checklist_pdf(self):
        db = mem()
        db.set_restaurant_name("Sample Catering")
        cid = db.add_checklist("Drop-off", [{"kind": "section", "name": "Food"},
                                            {"kind": "item", "name": "Chafing dish", "qty": 4},
                                            {"kind": "section", "name": "Dining Ware"},
                                            {"kind": "item", "name": "Sterno", "qty": 8}])
        ev = rotary(db)
        ev.update(date="2026-12-20", address="City Hall")
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        pdf.checklist_pdf(db, db.get_checklist(cid), ev, path)
        text = pdf_text(path)
        for word in ("Sample Catering", "Packing Checklist", "Drop-off", "Rotary Club",
                     "Local Rotary", "2026-12-20", "City Hall", "FOOD", "DINING WARE",
                     "Chafing dish", "Sterno", "Packed", "Loaded", "Returned", "Packed by",
                     "Checked by", "Date", "NOTES"):
            self.assertIn(word, text, word)
        self.assertNotIn("Remarks", text)
        self.assertEqual(text.count("Returned"), 2)          # two lists side by side

    def test_long_checklist_goes_to_more_pages(self):
        db = mem()
        rows = [{"kind": "item", "name": f"Item {i}", "qty": 1} for i in range(150)]
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        pdf.checklist_pdf(db, {"name": "Big", "rows": rows}, {}, path)
        text = pdf_text(path)
        for i in (0, 75, 149):
            self.assertIn(f"Item {i}", text)
        self.assertGreaterEqual(text.count("\f"), 2)
        self.assertEqual(text.count("Checked by"), 1)


class Storage(unittest.TestCase):
    def test_events_and_templates_survive_a_restart(self):
        path = os.path.join(tempfile.mkdtemp(), "kitchen.db")
        db = Database(path)
        db.set_currency("$")
        ev = rotary(db)
        eid = db.save_event(ev)
        tid = db.save_event(dict(ev, event_name="Rotary menu"), is_template=True)
        db.add_checklist("Full Service", [{"kind": "item", "name": "Linens", "qty": 10}])
        db.close()
        db = Database(path)
        self.assertEqual([e["id"] for e in db.list_events(False)], [eid])
        self.assertEqual([e["id"] for e in db.list_events(True)], [tid])
        again = db.get_event(eid)["data"]
        self.assertEqual(catering.compute(db, again)["balance"], 1411.0)
        fresh = catering.from_template(db.get_event(tid)["data"])
        self.assertEqual(fresh["customer"], "")
        self.assertEqual(fresh["deposit"], 0.0)
        self.assertEqual(len(fresh["lines"]), 7)
        self.assertEqual(db.list_checklists()[0]["rows"][0]["name"], "Linens")
        db.close()

    def test_version(self):
        self.assertEqual(__version__, "0.3.27-beta")
        self.assertIn(("Catering", True), rules.MENU)


@gui_class
class CateringScreenTests(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui_catering
        self.app, self.db = make_app()
        ui_catering.ASK_ANSWERS.clear()

    def tearDown(self):
        self.app.destroy()

    def open(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_catering import CateringScreen
        self.app.show(HomeScreen); self.app.update()
        btn = [b for b in self.app.current.menu_buttons if b.cget("text") == "Catering"][0]
        self.assertTrue(fully_visible(self.app, btn))
        btn.invoke(); self.app.update()
        self.assertIsInstance(self.app.current, CateringScreen)
        return self.app.current

    def test_tabs_and_fit(self):
        scr = self.open()
        self.assertEqual([scr.nb.tab(t, "text") for t in scr.nb.tabs()],
                         ["Event", "Cost Card", "Checklist", "Client Menu"])
        for tab in (scr.event_tab, scr.card_tab, scr.check_tab, scr.client_menu_tab):
            scr.nb.select(tab); self.app.update(); self.app.update()
            for w in _walk(tab):
                if w.winfo_class() in ("TButton", "TEntry", "TCheckbutton") and w.winfo_ismapped():
                    self.assertTrue(fully_visible(self.app, w), (w.winfo_class(), str(w)))

    def test_rotary_through_the_screen(self):
        from brigadeos.ui_catering import ChargeDialog, LineDialog
        scr = self.open()
        ids = {n: recipe(self.db, n, f, p) for n, f, p in (
            ("Lasagna", 123.78, 50), ("Green beans", 11.90, 58), ("Corn", 13.05, 50),
            ("Roll", 3.59, 50), ("Lemonade", 10.50, 70))}
        scr.set_event_fields(customer="Rotary Club", event_name="Local Rotary",
                             service_style="Buffet", deposit="100",
                             client_provides="Client brings centerpieces.")
        scr.set_top(headcount=63, q_pct=8, fc_pct=32, buffer_pct=1, step="0.50")
        for name in ids:
            d = LineDialog(scr, None)
            d.src.set(name)
            if name == "Lemonade":
                d.qty.set("1.5")
            self.assertIsNotNone(d.save())
        d = LineDialog(scr, None)
        d.kind.set("manual"); d.kind_changed()
        d.name.set("Sheet cake"); d.cost.set("34"); d.mode.set("fixed"); d.qty.set("2")
        d.save()
        d = LineDialog(scr, None)
        d.kind.set("manual"); d.kind_changed()
        d.name.set("Pepsi"); d.cost.set("0.43"); d.billing.set("separate")
        d.save()
        scr.charges.selection_set("0")
        d = ChargeDialog(scr, 0)
        d.amount.set("546")
        d.save()
        scr.charges.selection_set("1")
        d = ChargeDialog(scr, 1)
        d.amount.set("20")
        d.save()
        self.app.update()
        c = scr.calc
        self.assertEqual(c["price_pp"], 15.0)
        self.assertAlmostEqual(c["subtotal"], 1511.0)
        self.assertAlmostEqual(c["balance"], 1411.0)
        self.assertEqual(scr.tot["price_pp"].cget("text"), "$15.00")
        self.assertEqual(scr.tot["balance"].cget("text"), "$1,411.00")
        self.assertIn("3.47", scr.mult_lab.cget("text"))
        pepsi = scr.lines.item(scr.lines.get_children()[-1], "values")
        self.assertIn("$1.50", pepsi[7])
        lasagna = scr.lines.item(scr.lines.get_children()[0], "values")
        self.assertIn("64 portions", lasagna[8])
        scr.flush()
        eid = scr.event_id
        self.assertTrue(eid)
        self.assertEqual(self.db.get_event(eid)["data"]["customer"], "Rotary Club")
        # Insert Above puts a line on top
        scr.lines.selection_set("0")
        d = LineDialog(scr, None, above=0)
        d.kind.set("manual"); d.kind_changed(); d.name.set("Ice"); d.cost.set("5")
        d.mode.set("fixed"); d.qty.set("1"); d.save()
        self.assertEqual(scr.ev["lines"][0]["name"], "Ice")
        # template, then reopen in a new screen
        tid = scr.save_template("Rotary dinner")
        from brigadeos.ui_catering import CateringScreen
        self.app.show(CateringScreen); self.app.update()
        self.assertEqual(self.app.current.event_id, eid)
        self.app.current.load_event(tid)
        self.assertIsNone(self.app.current.event_id)
        self.assertEqual(self.app.current.ev["customer"], "")
        self.assertEqual(len(self.app.current.ev["lines"]), 8)

    def test_bad_numbers_are_refused(self):
        scr = self.open()
        scr.set_top(fc_pct="abc")
        self.assertIn("must be a number", scr.status.cget("text"))
        scr.set_top(fc_pct="0")
        self.assertIn("above 0", scr.status.cget("text"))
        self.assertEqual(scr.ev["fc_pct"], 32.0)
        scr.set_top(headcount="6.5")
        self.assertIn("whole number", scr.status.cget("text"))

    def test_checklist_tab(self):
        from brigadeos.ui_catering import RowDialog
        scr = self.open()
        cid = scr.new_checklist("Drop-off")
        scr.new_checklist("Bar")
        self.assertEqual(list(scr.check_cb.cget("values")), ["Drop-off", "Bar"])
        scr.check_cb.current(0); scr.pick_checklist()
        d = RowDialog(scr, None); d.kind.set("section"); d.name.set("Food"); d.save()
        d = RowDialog(scr, None); d.name.set("Chafing dish"); d.qty.set("4"); d.save()
        scr.check_tree.selection_set("1")
        d = RowDialog(scr, None, above=1); d.name.set("Sterno"); d.qty.set("8"); d.save()
        self.assertEqual([r["name"] for r in self.db.get_checklist(cid)["rows"]],
                         ["Food", "Sterno", "Chafing dish"])
        path = os.path.join(tempfile.mkdtemp(), "c.pdf")
        self.assertEqual(scr.print_checklist(path), path)
        self.assertIn("Chafing dish", pdf_text(path))

    def test_event_list_dialog(self):
        from brigadeos.ui_catering import EventListDialog
        ev = rotary(self.db)
        eid = self.db.save_event(ev)
        self.db.save_event(dict(ev, event_name="Rotary menu"), is_template=True)
        scr = self.open()
        dlg = EventListDialog(scr); self.app.update()
        kinds = [dlg.tree.item(i, "values")[0] for i in dlg.tree.get_children()]
        self.assertEqual(kinds, ["Event", "Template"])
        dlg.tree.selection_set(str(eid))
        dlg.open_selected()
        self.assertEqual(scr.event_id, eid)
        self.assertEqual(scr.event_vars["event_name"].get(), "Local Rotary")

    def test_home_with_name_and_reminder_still_fits_1024x768(self):
        from brigadeos import backup
        from brigadeos.ui import HomeScreen
        self.db.set_restaurant_name("Sample Kitchen Catering")
        self.app.show(HomeScreen); self.app.update(); self.app.update()
        center = self.app.current.winfo_children()[0]
        self.assertTrue(backup.reminder(self.db) is None or len(self.app.current.menu_buttons) == 13)
        for w in center.winfo_children():
            self.assertTrue(fully_visible(self.app, w), w.winfo_class())

    def test_settings_contact_line(self):
        from brigadeos.ui_settings import SettingsScreen
        self.app.show(SettingsScreen); self.app.update()
        scr = self.app.current
        scr.contact_var.set("010-1234-5678")
        scr.save_contact()
        self.assertEqual(self.db.business_contact(), "010-1234-5678")


if __name__ == "__main__":
    unittest.main()
