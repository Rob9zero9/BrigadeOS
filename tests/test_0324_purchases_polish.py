# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.24-beta: Purchase Log, plain 8-4 shifts, Repeat Week, window geometry, polish."""
import datetime
import os
import sqlite3
import tempfile
import unittest

from brigadeos import __version__, db, pl, ui, ui_common, ui_pl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEEK = datetime.date(2026, 12, 20)   # Sunday


class Test0324Version(unittest.TestCase):
    def test_version_and_changelog(self):
        self.assertEqual(__version__, "0.3.26-beta")
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.24-beta (2026-12-21)", log)
        self.assertLess(log.index("## 0.3.24-beta"), log.index("## 0.3.23-beta"))



class Base(unittest.TestCase):
    def setUp(self):
        self.db = db.Database(":memory:")
        self.db.set_restaurant_name("Sample Kitchen")

    def tearDown(self):
        self.db.conn.close()


class Test0324PurchaseCRUD(Base):
    def test_add_edit_remove_list_totals(self):
        a = self.db.add_pl_purchase("2026-12-21", "Prime Vendor (Sysco)", "food_storeroom",
                                    1420.50, "Inv #44821")
        b = self.db.add_pl_purchase("2026-12-22", "Local / Specialty (Produce)", "food_direct",
                                    310.00, "Inv #902")
        c = self.db.add_pl_purchase("2026-12-22", "Coca-Cola", "beverage", 185.00, "Inv #CC-774")
        d = self.db.add_pl_purchase("2026-12-22", "Grocery Run", "food_direct", 24.75,
                                    "Sour cream run")
        e = self.db.add_pl_purchase("2026-12-29", "Prime Vendor", "food_storeroom", 500.00)
        rows = self.db.list_pl_purchases("2026-12-20", "2026-12-26")
        self.assertEqual([r["id"] for r in rows], [a, b, c, d])
        self.assertEqual(rows[0]["vendor"], "Prime Vendor (Sysco)")
        self.assertTrue(rows[0]["created_at"])
        month = self.db.list_pl_purchases("2026-12-01", "2026-12-31")
        self.assertEqual(len(month), 5)
        self.assertIn(e, [r["id"] for r in month])

        tot = self.db.sum_pl_purchases("2026-12-20", "2026-12-26")
        self.assertAlmostEqual(tot["food_direct"], 334.75)
        self.assertAlmostEqual(tot["food_storeroom"], 1420.50)
        self.assertAlmostEqual(tot["beverage"], 185.00)

        self.db.update_pl_purchase(d, "2026-12-23", "Grocery Run", "food_direct", 30.00, "cream")
        row = self.db.get_pl_purchase(d)
        self.assertEqual(row["purchase_date"], "2026-12-23")
        self.assertAlmostEqual(row["amount"], 30.00)
        self.assertEqual(row["note"], "cream")

        self.db.delete_pl_purchase(b)
        self.assertIsNone(self.db.get_pl_purchase(b))
        tot = self.db.sum_pl_purchases("2026-12-20", "2026-12-26")
        self.assertAlmostEqual(tot["food_direct"], 30.00)

    def test_bad_input_refused(self):
        with self.assertRaises(ValueError):
            self.db.add_pl_purchase("Dec 22", "X", "food_direct", 1)
        with self.assertRaises(ValueError):
            self.db.add_pl_purchase("2026-12-22", "X", "food", 1)
        with self.assertRaises(ValueError):
            self.db.add_pl_purchase("2026-12-22", "X", "beverage", -5)

    def test_schema_version_unchanged(self):
        self.assertEqual(db.SCHEMA_VERSION, 15)
        names = {r[0] for r in self.db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("pl_purchases", names)


class Test0324PurchaseMath(Base):
    def add_pull(self, day, kg=4):
        item_id = self.db.add_item({
            "area": "Dry", "description": "Beef Striploin", "on_hand": 20, "unit": "kg",
            "pack_count": 1, "pack_size": "cs", "purchase_weight": 10, "weight_unit": "kg",
            "price": 100.0,
        })   # $10 per kg
        self.db.save_pull_line(day, 1, {
            "shift": "AM", "station": "Grill", "location": "Dry",
            "item_id": item_id, "item_name": "Beef Striploin", "unit": "kg",
            "qty_pulled": kg, "qty_returned": 0, "is_transfer": 0, "is_staff_meal": 0,
        })

    def log_week(self):
        self.db.add_pl_purchase("2026-12-21", "Prime Vendor (Sysco)", "food_storeroom", 1420.50)
        self.db.add_pl_purchase("2026-12-22", "Local / Specialty (Produce)", "food_direct", 310.00)
        self.db.add_pl_purchase("2026-12-22", "Coca-Cola", "beverage", 185.00)
        self.db.add_pl_purchase("2026-12-22", "Grocery Run", "food_direct", 24.75)

    def test_week_food_cost_pulls_plus_direct_only(self):
        self.add_pull("2026-12-21", 4)      # $40
        self.log_week()
        rep = pl.compute_week_pl(self.db, WEEK)
        # 40 pulls + 310 + 24.75 direct; storeroom 1420.50 NOT added
        self.assertAlmostEqual(rep["cost_of_sales"]["food"], 374.75)
        self.assertAlmostEqual(rep["cost_of_sales"]["bev"], 185.00)

    def test_week_override_still_wins(self):
        self.log_week()
        self.db.save_pl_week_meta("2026-12-20", food_cost_override=99.0)
        rep = pl.compute_week_pl(self.db, WEEK)
        self.assertAlmostEqual(rep["cost_of_sales"]["food"], 99.0)

    def test_month_food_cost_all_food_purchases(self):
        self.log_week()
        self.db.add_pl_purchase("2026-12-29", "Prime Vendor", "food_storeroom", 500.00)
        self.db.save_pl_month_meta("2026-12", beg_food_inv=6489, end_food_inv=4989,
                                   beg_bev_inv=4568, end_bev_inv=5689,
                                   staff_meals=1800, comp_meals=500)
        rep = pl.compute_month_pl(self.db, 2026, 12)
        purchases = 1420.50 + 310.00 + 24.75 + 500.00
        self.assertAlmostEqual(rep["cost_of_sales"]["food"],
                               round(6489 + purchases - 4989 - 1800 - 500, 2))
        self.assertAlmostEqual(rep["cost_of_sales"]["bev"], round(4568 + 185.00 - 5689, 2))

    def test_beverage_rolls_into_week_month_quarter_year(self):
        self.db.add_pl_purchase("2026-12-22", "Coca-Cola", "beverage", 185.00)
        self.db.add_pl_purchase("2026-11-10", "Coca-Cola", "beverage", 100.00)
        self.db.add_pl_purchase("2026-02-10", "Coca-Cola", "beverage", 50.00)
        for mk in ("2026-12", "2026-11", "2026-10", "2026-02"):
            self.db.save_pl_month_meta(mk, beg_bev_inv=0, end_bev_inv=0)
        self.assertAlmostEqual(pl.compute_week_pl(self.db, WEEK)["cost_of_sales"]["bev"], 185.0)
        self.assertAlmostEqual(pl.compute_month_pl(self.db, 2026, 12)["cost_of_sales"]["bev"], 185.0)
        fy = self.db.get_pl_fy_start_month()
        fy_year, q = pl.quarter_for_month(2026, 12, fy)
        qrep = pl.compute_quarter_pl(self.db, fy_year, q)
        self.assertAlmostEqual(qrep["cost_of_sales"]["bev"], 285.0)
        yrep = pl.compute_year_pl(self.db, fy_year)
        self.assertAlmostEqual(yrep["cost_of_sales"]["bev"], 335.0)

    def test_legacy_daily_invoices_still_counted(self):
        # written straight into the 0.3.23 columns after the database opened
        self.db.save_pl_daily_sale("2026-12-22", food_sales=1000, bev_sales=200,
                                   direct_food_invoices=260, bev_invoices=60)
        self.db.add_pl_purchase("2026-12-22", "Grocery Run", "food_direct", 24.75)
        self.db.add_pl_purchase("2026-12-22", "Coca-Cola", "beverage", 185.00)
        rep = pl.compute_week_pl(self.db, WEEK)
        self.assertAlmostEqual(rep["cost_of_sales"]["food"], 284.75)
        self.assertAlmostEqual(rep["cost_of_sales"]["bev"], 245.00)
        self.db.save_pl_month_meta("2026-12", beg_food_inv=0, end_food_inv=0,
                                   beg_bev_inv=0, end_bev_inv=0)
        m = pl.compute_month_pl(self.db, 2026, 12)
        self.assertAlmostEqual(m["cost_of_sales"]["food"], 284.75)
        self.assertAlmostEqual(m["cost_of_sales"]["bev"], 245.00)


class Test0324LegacyMigration(unittest.TestCase):
    def test_0323_daily_invoices_move_into_purchase_log_once(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            path = os.path.join(tmp.name, "old.db")
            d = db.Database(path)
            d.conn.execute(
                "INSERT INTO pl_daily_sales(day, food_sales, bev_sales, direct_food_invoices, "
                "bev_invoices) VALUES('2026-12-15', 1000, 200, 260, 60)")
            d.conn.execute(
                "INSERT INTO pl_daily_sales(day, food_sales, bev_sales, direct_food_invoices, "
                "bev_invoices) VALUES('2026-12-16', 1000, 200, 0, 0)")
            d.conn.commit()
            before = pl.compute_week_pl(d, datetime.date(2026, 12, 13))
            d.conn.close()

            d = db.Database(path)    # opening again runs the one-time move
            rows = d.list_pl_purchases("2026-12-01", "2026-12-31")
            self.assertEqual(len(rows), 2)
            self.assertEqual({r["vendor"] for r in rows}, {"Imported daily total"})
            self.assertEqual({r["category"] for r in rows}, {"food_direct", "beverage"})
            legacy = d.sum_pl_daily_sales("2026-12-01", "2026-12-31")
            self.assertEqual(legacy["direct_food_invoices"], 0.0)
            self.assertEqual(legacy["bev_invoices"], 0.0)
            self.assertEqual(legacy["food_sales"], 2000.0)
            after = pl.compute_week_pl(d, datetime.date(2026, 12, 13))
            self.assertAlmostEqual(after["cost_of_sales"]["food"], before["cost_of_sales"]["food"])
            self.assertAlmostEqual(after["cost_of_sales"]["food"], 260.0)
            self.assertAlmostEqual(after["cost_of_sales"]["bev"], 60.0)
            d.migrate()              # running again moves nothing
            self.assertEqual(len(d.list_pl_purchases("2026-12-01", "2026-12-31")), 2)
            d.conn.close()
        finally:
            tmp.cleanup()


class Test0324ShiftParser(unittest.TestCase):
    def test_plain_and_marked_shifts(self):
        cases = {
            "8-4": 8.0, "7-4": 9.0, "9-5": 8.0, "10-6": 8.0, "11-7": 8.0,
            "8a-4p": 8.0, "8am-4pm": 8.0, "14:00-22:00": 8.0, "6p-2a": 8.0,
            "22:00-06:00": 8.0, "22-6": 8.0, "8": 8.0, "7.5": 7.5, "Off": 0.0, "": 0.0,
            "8 to 4": 8.0,
        }
        for text, hours in cases.items():
            self.assertAlmostEqual(pl.parse_shift_hours(text), hours, msg=text)

    def test_typo_separators_refused(self):
        for text in ("8s-4p", "8t-4p", "8o-4p", "8a-4o"):
            with self.assertRaises(ValueError, msg=text):
                pl.parse_shift_hours(text)


class Test0324WindowGeometry(unittest.TestCase):
    def test_parse(self):
        self.assertIsNone(ui.parse_window_geometry(None))
        self.assertIsNone(ui.parse_window_geometry("junk"))
        g = ui.parse_window_geometry('{"w": 1000, "h": 700, "x": 10, "y": 20, "maximized": true}')
        self.assertEqual(g, {"w": 1000, "h": 700, "x": 10, "y": 20, "maximized": True})

    def test_clamp_keeps_window_on_screen_above_taskbar(self):
        # normal case unchanged
        self.assertEqual(ui.clamp_window_geometry(1000, 700, 50, 20, 1920, 1080),
                         (1000, 700, 50, 20))
        # too big for a 1366x768 laptop
        w, h, x, y = ui.clamp_window_geometry(2000, 1500, 0, 0, 1366, 768)
        self.assertLessEqual(w, 1366)
        self.assertLessEqual(y + h + ui.TITLEBAR_MARGIN, 768 - ui.TASKBAR_MARGIN)
        # saved on a monitor that is gone: far off to the right and below
        w, h, x, y = ui.clamp_window_geometry(1200, 760, 5000, 4000, 1920, 1080)
        self.assertLessEqual(x + w, 1920)
        self.assertLessEqual(y + h + ui.TITLEBAR_MARGIN, 1080 - ui.TASKBAR_MARGIN)
        # negative positions come back on screen
        w, h, x, y = ui.clamp_window_geometry(1200, 760, -800, -300, 1920, 1080)
        self.assertEqual((x, y), (0, 0))
        self.assertEqual(ui.format_window_geometry(800, 600, 5, 6), "800x600+5+6")

    def test_save_and_restore_setting(self):
        ui_common.HEADLESS_DIALOGS = True
        tmp = tempfile.TemporaryDirectory()
        old = os.environ.get("BRIGADEOS_DB")
        try:
            path = os.path.join(tmp.name, "win.db")
            d = db.Database(path)
            d.set_currency("$")
            d.set_restaurant_name("Sample Kitchen")
            app = ui.App(d)
            app.geometry("1000x650+40+30")
            app.update()
            app.close_app()
            saved = ui.parse_window_geometry(d.get_setting(ui.WINDOW_GEOMETRY_KEY))
            self.assertIsNotNone(saved)
            self.assertEqual((saved["w"], saved["h"]), (1000, 650))
            d.conn.close()

            d = db.Database(path)
            app = ui.App(d)
            app.update()
            self.assertEqual((app.winfo_width(), app.winfo_height()), (1000, 650))
            app.destroy()
            d.conn.close()
        finally:
            if old is None:
                os.environ.pop("BRIGADEOS_DB", None)
            else:
                os.environ["BRIGADEOS_DB"] = old
            tmp.cleanup()


class Test0324Dialogs(unittest.TestCase):
    def setUp(self):
        ui_common.HEADLESS_DIALOGS = True
        self.app = ui.App(db.Database(":memory:"))
        self.app.db.set_currency("$")
        self.app.db.set_restaurant_name("Sample Kitchen")
        for name, pos, grp, pay in (("Sample Chef", "Executive Chef", "Management", "Salaried"),
                                    ("Sample Line Cook", "Line Cook", "Staff", "Hourly")):
            self.app.db.save_pl_employee({"name": name, "position": pos, "role_group": grp,
                                          "pay_type": pay})
        self.app.update_idletasks()
        self.app.show(ui_pl.PLScreen)
        self.app.update_idletasks()

    def tearDown(self):
        ui_common.HEADLESS_DIALOGS = False
        self.app.destroy()

    def test_sales_dialog_saves_sales_and_keeps_purchases(self):
        scr = self.app.current
        d = ui_pl.SalesInvoicesDialog(scr, self.app, WEEK, 2026, 12)
        self.app.update_idletasks()
        self.assertEqual(d.title(), "Enter Sales & Purchases")
        self.assertEqual([f for f, _ in d.ROWS], ["food_sales", "bev_sales"])
        days = pl.week_days(d.week_start)
        d.vars["food_sales"][1].set("1500")
        # a purchase logged in the tab
        d.p_date_var.set(days[2].isoformat())
        d.p_vendor_var.set("Grocery Run")
        d.p_type_var.set("Food - Direct")
        d.p_amount_var.set("24.75")
        d.p_note_var.set("Sour cream run")
        d._add_purchase()
        self.assertEqual(len(d.p_tree.get_children()), 1)
        self.assertEqual(d.p_amount_var.get(), "")
        pid = int(d.p_tree.get_children()[0])
        self.app.db.update_pl_purchase(pid, days[2].isoformat(), "Grocery Run", "food_direct",
                                       30.0, "Sour cream run")
        d._after_purchase_change()
        self.assertAlmostEqual(
            pl.purchases_for_range(self.app.db, days[0], days[-1])["food_direct"], 30.0)
        d._save()
        saved = self.app.db.list_pl_daily_sales(days[0].isoformat(), days[-1].isoformat())
        self.assertAlmostEqual(saved[days[1].isoformat()]["food_sales"], 1500.0)
        self.assertEqual(len(self.app.db.list_pl_purchases(days[0].isoformat(),
                                                           days[-1].isoformat())), 1)

    def test_repeat_week_and_lock(self):
        scr = self.app.current
        d = ui_pl.LaborScheduleDialog(scr, self.app, WEEK)
        self.app.update_idletasks()
        emps = self.app.db.list_pl_employees(active_only=True)
        prev = pl.week_days(WEEK - datetime.timedelta(days=7))
        for e in emps:
            for day in prev[1:6]:
                self.app.db.save_pl_shift(e["id"], day.isoformat(), "8-4", 8.0)
        d._repeat_week()
        self.app.update_idletasks()
        for eid, row in d.sch_vars.items():
            self.assertEqual([v.get() for v in row], ["", "8-4", "8-4", "8-4", "8-4", "8-4", ""])
            self.assertEqual(d.emp_tot_lbls[eid].cget("text"), "40")
        self.assertEqual(d.grand_tot_lbl.cget("text"), "80")
        self.assertEqual(str(d.lock_chk.cget("takefocus")), "0")
        d.lock_var.set(True)
        d._on_lock_toggle()
        self.assertEqual(str(d.repeat_btn.cget("state")), "disabled")
        d.destroy()

    def test_labor_buttons_above_table_and_close_packed_first(self):
        scr = self.app.current
        d = ui_pl.LaborScheduleDialog(scr, self.app, WEEK)
        self.app.update_idletasks()
        kids = d.tab_emp.pack_slaves()
        self.assertLess(kids.index(d.emp_tree) , len(kids))
        bar = [w for w in kids if isinstance(w, __import__("tkinter").Frame)][0]
        self.assertLess(kids.index(bar), kids.index(d.emp_tree))
        slaves = d.pack_slaves()
        bottom = [w for w in slaves if w.pack_info()["side"] == "bottom"]
        self.assertEqual(len(bottom), 1)
        self.assertLess(slaves.index(bottom[0]), slaves.index(d.nb))
        self.assertGreater(bottom[0].winfo_y() + bottom[0].winfo_height(), d.nb.winfo_y())
        self.assertLessEqual(bottom[0].winfo_y() + bottom[0].winfo_height(), d.winfo_height())
        d.destroy()


if __name__ == "__main__":
    unittest.main()
