# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.23-beta: comprehensive tests for Prime Cost & P&L."""
import datetime
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from brigadeos import __version__, backup, db, pl, pl_export, rules, ui, ui_common, ui_pl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Test0323VersionAndMenu(unittest.TestCase):
    def test_version_and_changelog(self):
        self.assertEqual(__version__, "0.3.25-beta")
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.23-beta (2026-12-21)", log)

    def test_home_menu_button_10(self):
        labels = [label for label, _ in rules.MENU]
        self.assertIn("Catering", labels)
        self.assertIn("Prime Cost & P&L", labels)
        self.assertIn("Nutrition", labels)
        self.assertEqual(labels[-2], "Settings & Backup")
        self.assertEqual(labels[-1], "How to Use BrigadeOS")
        self.assertEqual(len(labels), 13)

    def test_no_forbidden_name_in_new_files(self):
        for rel in ("brigadeos/pl.py", "brigadeos/pl_export.py", "brigadeos/ui_pl.py",
                    "tests/test_0323_pl.py"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                txt = fh.read()
            if rel != "tests/test_0323_pl.py":
                self.assertNotIn("derrek", txt.lower())
                self.assertNotIn("cooked up by robert", txt.lower())


class Test0323PLLogic(unittest.TestCase):
    def setUp(self):
        self.db = db.Database(":memory:")
        self.db.set_restaurant_name("Rob's Bar & Grill")

    def tearDown(self):
        self.db.conn.close()

    def test_shift_parsing(self):
        self.assertEqual(pl.parse_shift_hours(""), 0.0)
        self.assertEqual(pl.parse_shift_hours("Off"), 0.0)
        self.assertEqual(pl.parse_shift_hours("8"), 8.0)
        self.assertEqual(pl.parse_shift_hours("7.5"), 7.5)
        self.assertEqual(pl.parse_shift_hours("8a-4p"), 8.0)
        self.assertEqual(pl.parse_shift_hours("10:30a-6:30p"), 8.0)
        self.assertEqual(pl.parse_shift_hours("6p-2a"), 8.0)
        self.assertEqual(pl.parse_shift_hours("14:00-22:00"), 8.0)
        with self.assertRaises(ValueError):
            pl.parse_shift_hours("nonsense")

    def test_week_food_cost_from_pulls_and_directs_and_override(self):
        # Add a Dry storeroom item: $10 per kg
        item_id = self.db.add_item({
            "area": "Dry", "description": "Beef Striploin", "on_hand": 20, "unit": "kg",
            "pack_count": 1, "pack_size": "cs", "purchase_weight": 10, "weight_unit": "kg",
            "price": 100.0,
        })
        # Week of Dec 13 - Dec 19, 2026 (Sun=2026-12-13)
        # Normal pull: 5 kg pulled, 1 kg returned -> net 4 kg = $40
        self.db.save_pull_line("2026-12-14", 1, {
            "shift": "AM", "station": "Grill", "location": "Dry",
            "item_id": item_id, "item_name": "Beef Striploin", "unit": "kg",
            "qty_pulled": 5, "qty_returned": 1, "is_transfer": 0, "is_staff_meal": 0,
        })
        # Transfer line: must be EXCLUDED from food cost
        self.db.save_pull_line("2026-12-14", 2, {
            "shift": "AM", "station": "Prep", "location": "Dry",
            "item_id": item_id, "item_name": "Beef Striploin", "unit": "kg",
            "qty_pulled": 3, "qty_returned": 0, "is_transfer": 1, "is_staff_meal": 0,
        })
        # Staff meal line: must be EXCLUDED from food cost
        self.db.save_pull_line("2026-12-15", 1, {
            "shift": "PM", "station": "Line", "location": "Dry",
            "item_id": item_id, "item_name": "Beef Striploin", "unit": "kg",
            "qty_pulled": 2, "qty_returned": 0, "is_transfer": 0, "is_staff_meal": 1,
        })

        # Sales & direct invoices for the week
        self.db.save_pl_daily_sale("2026-12-14", food_sales=1000, bev_sales=200,
                                   direct_food_invoices=260, bev_invoices=60)
        rep = pl.compute_week_pl(self.db, datetime.date(2026, 12, 13))
        # Pulls ($40) + Direct Food Invoices ($260) = $300
        self.assertAlmostEqual(rep["cost_of_sales"]["food"], 300.0)
        self.assertAlmostEqual(rep["cost_of_sales"]["bev"], 60.0)
        self.assertAlmostEqual(rep["sales"]["total"], 1200.0)
        self.assertIn("Daily Pull Sheet", rep["cost_of_sales"]["note"])

        # Manual override replaces pulls + directs
        self.db.save_pl_week_meta("2026-12-13", food_cost_override=420.0)
        rep2 = pl.compute_week_pl(self.db, datetime.date(2026, 12, 13))
        self.assertAlmostEqual(rep2["cost_of_sales"]["food"], 420.0)
        self.assertIn("manual override", rep2["cost_of_sales"]["note"])

    def test_month_food_cost_formula_and_inventory_valuation(self):
        # Add items for live valuation
        self.db.add_item({
            "area": "Dry", "description": "Flour", "on_hand": 10, "unit": "kg",
            "pack_count": 1, "pack_size": "bg", "purchase_weight": 10, "weight_unit": "kg",
            "price": 50.0,
        })
        self.db.add_item({
            "area": "Bar", "description": "House Gin", "on_hand": 5, "unit": "btl",
            "pack_count": 1, "pack_size": "btl", "purchase_weight": 1, "weight_unit": "btl",
            "price": 20.0,
        })
        val = pl.live_inventory_valuation(self.db)
        self.assertAlmostEqual(val["food_value"], 50.0)
        self.assertAlmostEqual(val["bev_value"], 100.0)

        # Month Dec 2026: Beg 6489 + Purchases 65013 - End 4989 - Staff 1800 - Comp 500 = 64213
        self.db.save_pl_daily_sale("2026-12-10", food_sales=181775, bev_sales=42333,
                                   direct_food_invoices=65013, bev_invoices=16598)
        self.db.save_pl_month_meta("2026-12", beg_food_inv=6489, end_food_inv=4989,
                                   beg_bev_inv=4568, end_bev_inv=5689,
                                   staff_meals=1800, comp_meals=500)
        rep = pl.compute_month_pl(self.db, 2026, 12)
        self.assertAlmostEqual(rep["cost_of_sales"]["food"], 64213.0)
        self.assertAlmostEqual(rep["cost_of_sales"]["bev"], 15477.0)
        self.assertAlmostEqual(rep["cost_of_sales"]["total"], 79690.0)
        self.assertAlmostEqual(rep["gross_profit"]["total"], 224108.0 - 79690.0)

    def test_cross_month_labor_split_by_day(self):
        # Week Sun Nov 29, 2026 - Sat Dec 5, 2026 (2 days in Nov, 5 days in Dec)
        cook_id = self.db.save_pl_employee({
            "name": "Sample Cook", "position": "Line Cook",
            "role_group": "Staff", "pay_type": "Hourly", "pay_rate": 20.0,
        })
        mgr_id = self.db.save_pl_employee({
            "name": "Sample Manager", "position": "Chef",
            "role_group": "Management", "pay_type": "Salaried",
            "pay_rate": 5200.0, "salary_period": "month",  # $1,200/wk
        })
        self.db.set_pl_benefits_pct(10.0)

        # Cook works 8h on Nov 29, 8h on Nov 30 (16h in Nov = $320),
        # and 8h on Dec 1, 8h on Dec 2, 8h on Dec 3 (24h in Dec = $480)
        for day in ("2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03"):
            self.db.save_pl_shift(cook_id, day, "8a-4p", 8.0)

        # Full week check
        wk = pl.compute_labor(self.db, "2026-11-29", "2026-12-05")
        self.assertAlmostEqual(wk["management"], 1200.0)
        self.assertAlmostEqual(wk["staff"], 800.0)
        self.assertAlmostEqual(wk["benefits"], 200.0)
        self.assertAlmostEqual(wk["total"], 2200.0)

        # Split by day: Nov 29-30 (2 days) + Dec 1-5 (5 days) == Full week!
        nov_part = pl.compute_labor(self.db, "2026-11-29", "2026-11-30")
        dec_part = pl.compute_labor(self.db, "2026-12-01", "2026-12-05")
        self.assertAlmostEqual(nov_part["staff"], 320.0)
        self.assertAlmostEqual(dec_part["staff"], 480.0)
        self.assertAlmostEqual(nov_part["management"] + dec_part["management"], 1200.0, places=1)
        self.assertAlmostEqual(nov_part["total"] + dec_part["total"], 2200.0, places=1)

        math_txt = pl.format_pay_math(self.db, "2026-11-29", "$")
        self.assertIn("Sample Manager", math_txt)
        self.assertIn("40 hrs x $20.00 = $800.00", math_txt)

    def test_expense_remove_preserves_historical_months(self):
        groups_nov = self.db.list_pl_expense_groups("other_controllable", "2026-11")
        doe = groups_nov[0]
        first_line = doe["lines"][0]
        # Save $500 in Nov 2026 and $400 in Dec 2026
        self.db.set_pl_expense_value(first_line["id"], "2026-11", 500.0)
        self.db.set_pl_expense_value(first_line["id"], "2026-12", 400.0)
        # Remove line from Dec 2026 onward
        self.db.remove_pl_expense_line(first_line["id"], "2026-12")

        # Nov 2026 keeps its saved line and $500!
        nov_ids = [ln["id"] for g in self.db.list_pl_expense_groups("other_controllable", "2026-11")
                   for ln in g["lines"]]
        self.assertIn(first_line["id"], nov_ids)
        rep_nov = pl.compute_month_pl(self.db, 2026, 11)
        self.assertAlmostEqual(rep_nov["other_controllable"]["total"], 500.0)

        # Dec 2026 and Jan 2027 do NOT show the removed line
        dec_ids = [ln["id"] for g in self.db.list_pl_expense_groups("other_controllable", "2026-12")
                   for ln in g["lines"]]
        self.assertNotIn(first_line["id"], dec_ids)
        rep_dec = pl.compute_month_pl(self.db, 2026, 12)
        self.assertAlmostEqual(rep_dec["other_controllable"]["total"], 0.0)

    def test_fiscal_year_october_quarters_and_year_breakdown(self):
        self.db.set_pl_fy_start_month(10)  # October -> FY27 is Oct 2026 - Sep 2027
        self.assertEqual(pl.fiscal_year_for_month(2026, 10, 10), 2027)
        self.assertEqual(pl.fiscal_year_for_month(2027, 9, 10), 2027)
        self.assertEqual(pl.format_quarter_label(2027, 1, 10), "FY27 Q1 (Oct - Dec 2026)")
        self.assertEqual(pl.format_year_label(2027, 10), "FY27 (Oct 2026 - Sep 2027)")

        # Put sales in Q1 (Oct 2026) and Q2 (Jan 2027)
        self.db.save_pl_daily_sale("2026-10-15", food_sales=10000, bev_sales=2000,
                                   direct_food_invoices=3000, bev_invoices=500)
        self.db.save_pl_daily_sale("2027-01-15", food_sales=15000, bev_sales=3000,
                                   direct_food_invoices=6000, bev_invoices=1000)

        q1 = pl.compute_quarter_pl(self.db, 2027, 1)
        self.assertAlmostEqual(q1["sales"]["total"], 12000.0)
        self.assertAlmostEqual(q1["cost_of_sales"]["total"], 3500.0)

        yr = pl.compute_year_pl(self.db, 2027)
        self.assertEqual(yr["period_label"], "FY27 (Oct 2026 - Sep 2027)")
        self.assertAlmostEqual(yr["sales"]["total"], 30000.0)
        self.assertEqual(len(yr["quarters"]), 4)
        self.assertAlmostEqual(yr["quarters"][0]["sales"], 12000.0)
        self.assertAlmostEqual(yr["quarters"][1]["sales"], 18000.0)
        self.assertAlmostEqual(yr["quarters"][2]["sales"], 0.0)

    def test_target_flags_only_when_out_of_tolerance(self):
        self.assertIsNone(pl.target_status(35.9, 36.0, 40.0))
        self.assertIsNone(pl.target_status(36.0, 36.0, 40.0))
        self.assertEqual(pl.target_status(36.1, 36.0, 40.0), "warn")
        self.assertEqual(pl.target_status(40.0, 36.0, 40.0), "warn")
        self.assertEqual(pl.target_status(40.1, 36.0, 40.0), "red")
        self.assertIsNone(pl.target_status(None, 36.0, 40.0))


class Test0323ExportsAndBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "kitchen.db")
        self.db = db.Database(self.db_path)
        self.db.set_restaurant_name("Rob's Bar & Grill")
        self.db.set_pl_fy_start_month(10)
        emp_id = self.db.save_pl_employee({
            "name": "Sample Chef", "position": "Sous Chef",
            "role_group": "Management", "pay_type": "Salaried",
            "pay_rate": 4800.0, "salary_period": "month",
        })
        self.db.save_pl_shift(emp_id, "2026-12-14", "8a-4p", 8.0)
        self.db.save_pl_daily_sale("2026-12-14", food_sales=20000, bev_sales=5000,
                                   direct_food_invoices=7500, bev_invoices=1500)

    def tearDown(self):
        self.db.conn.close()
        self.tmp.cleanup()

    def test_pl_pdf_and_year_pdf_no_pay_rates(self):
        rep_m = pl.compute_month_pl(self.db, 2026, 12)
        p_month = os.path.join(self.tmp.name, "month.pdf")
        pl_export.pl_pdf(self.db, rep_m, p_month)
        with open(p_month, "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"%PDF-1.4"))
        self.assertIn(b"PRIME COST", raw)
        self.assertIn(b"Prepared by:", raw)
        self.assertIn(b"Signature:", raw)
        # Never show individual pay rates or forbidden branding
        self.assertNotIn(b"4,800.00", raw)
        self.assertNotIn(b"Sample Chef", raw)
        self.assertNotIn(b"Cooked up by", raw)

        rep_y = pl.compute_year_pl(self.db, 2027)
        p_year = os.path.join(self.tmp.name, "year.pdf")
        pl_export.pl_pdf(self.db, rep_y, p_year)
        with open(p_year, "rb") as fh:
            yraw = fh.read()
        self.assertIn(b"QUARTERLY BREAKDOWN", yraw)
        self.assertIn(b"Fiscal Year Total", yraw)

    def test_schedule_pdf_landscape_and_wage_free(self):
        p_sch = os.path.join(self.tmp.name, "schedule.pdf")
        pl_export.schedule_pdf(self.db, datetime.date(2026, 12, 13), p_sch)
        with open(p_sch, "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"%PDF-1.4"))
        self.assertIn(b"Weekly Kitchen Schedule", raw)
        self.assertIn(b"Sample Chef", raw)
        self.assertIn(b"8a-4p", raw)
        # Landscape MediaBox: width > height (e.g. 841.89 x 595.28 or 792 x 612)
        self.assertIn(b"MediaBox [0 0 841.89 595.28]", raw)
        # Zero wages or dollar signs on the schedule!
        self.assertNotIn(b"4,800", raw)
        self.assertNotIn(b"4800", raw)
        self.assertNotIn(b"$", raw)

    def test_excel_export_valid_xlsx_and_year_tab(self):
        rep_m = pl.compute_month_pl(self.db, 2026, 12)
        xm = os.path.join(self.tmp.name, "month.xlsx")
        pl_export.pl_excel(self.db, rep_m, xm)
        with zipfile.ZipFile(xm, "r") as zf:
            names = zf.namelist()
            self.assertIn("xl/worksheets/sheet1.xml", names)
            self.assertNotIn("xl/worksheets/sheet2.xml", names)
            for n in names:
                ET.fromstring(zf.read(n))

        rep_y = pl.compute_year_pl(self.db, 2027)
        xy = os.path.join(self.tmp.name, "year.xlsx")
        pl_export.pl_excel(self.db, rep_y, xy)
        with zipfile.ZipFile(xy, "r") as zf:
            names = zf.namelist()
            self.assertIn("xl/worksheets/sheet1.xml", names)
            self.assertIn("xl/worksheets/sheet2.xml", names)
            wb = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertIn("Quarterly Breakdown", wb)
            for n in names:
                ET.fromstring(zf.read(n))

    def test_backup_and_restore_preserves_pl_data(self):
        bak = backup.back_up_now(self.db, folder=self.tmp.name)
        # Wipe sales in live DB, then restore
        self.db.conn.execute("DELETE FROM pl_daily_sales")
        self.db.conn.commit()
        self.assertEqual(self.db.sum_pl_daily_sales("2026-12-01", "2026-12-31")["food_sales"], 0.0)
        backup.restore(self.db, bak)
        self.assertEqual(self.db.sum_pl_daily_sales("2026-12-01", "2026-12-31")["food_sales"], 20000.0)


class Test0323PLGuiSmoke(unittest.TestCase):
    def setUp(self):
        ui_common.HEADLESS_DIALOGS = True
        self.app = ui.App(db.Database(":memory:"))
        self.app.db.set_restaurant_name("Rob's Bar & Grill")
        self.app.db.save_pl_employee({
            "name": "Sample Line Cook", "position": "Line Cook",
            "role_group": "Staff", "pay_type": "Hourly", "pay_rate": 18.0,
        })
        self.app.update_idletasks()

    def tearDown(self):
        ui_common.HEADLESS_DIALOGS = False
        self.app.destroy()

    def test_pl_screen_views_and_dialogs(self):
        self.app.show(ui_pl.PLScreen)
        self.app.update_idletasks()
        scr = self.app.current
        self.assertIsInstance(scr, ui_pl.PLScreen)

        for ptype in ("week", "month", "quarter", "year"):
            scr.set_period_type(ptype)
            self.app.update_idletasks()
            self.assertEqual(scr.report["period_type"], ptype)

        scr.set_period_type("month")
        scr.toggle_section("labor")
        scr.toggle_section("other_controllable")
        self.app.update_idletasks()

        # Open each dialog cleanly
        d1 = ui_pl.SalesInvoicesDialog(scr, self.app, scr.cur_week_start, scr.cur_year, scr.cur_month)
        self.app.update_idletasks()
        d1.destroy()

        d2 = ui_pl.LaborScheduleDialog(scr, self.app, scr.cur_week_start)
        self.app.update_idletasks()
        # Verify week lock disables shift entries
        d2.lock_var.set(True)
        d2._on_lock_toggle()
        self.assertTrue(all(str(e.cget("state")) == "disabled" for e in d2.sch_entries))
        d2.destroy()

        d3 = ui_pl.PayRatesDialog(scr, self.app, scr.cur_week_start)
        self.app.update_idletasks()
        d3.destroy()

        d4 = ui_pl.TargetsFYDialog(scr, self.app)
        self.app.update_idletasks()
        d4.destroy()


if __name__ == "__main__":
    unittest.main()
