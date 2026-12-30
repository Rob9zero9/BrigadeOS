"""0.3.21: Daily Pull Sheet (Inventory > Tools > Daily Pull Sheet...).

A log of what was pulled from storage, typed back in from the printed sheet. It never
changes Inventory on hand. Storeroom items only (no Chemical). Lines can use a case or the
item's base unit, house-made lines can be ticked Transfer, any line can be marked Staff
Meal. The printed sheet has 24 lines, the chef's pre-filled items first, and no prices.
"""
import datetime
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import HAVE_DISPLAY  # noqa: E402

DAY = "2026-12-17"


def sample_items(db):
    ids = {}
    for key, area, desc, unit, price in (
            ("beef", "Freezer", "Sample beef tenderloin", "lb", 14.0),
            ("shrimp", "Freezer", "Sample peeled shrimp", "lb", 9.0),
            ("oil", "Dry", "Sample olive oil", "L", 8.0),
            ("pine", "Dry", "Sample canned pineapple", "cn", 2.5),
            ("wine", "Bar", "Sample house red wine", "btl", 7.0),
            ("rice", "Dry", "Sample rice", "lb", 1.0),
            ("bleach", "Chemical", "Sample bleach", "jug", 4.0)):
        ids[key] = db.add_item(dict(area=area, description=desc, unit=unit, price=price,
                                    on_hand=10))
    ids["demi"] = db.add_item(dict(area="House-Made", description="Sample demi-glace",
                                   unit="qt", on_hand=3))
    return ids


def line(**kw):
    out = dict(shift="AM", station="Grill", location="Freezer", item_id=None, item_name="",
               unit="lb", qty_pulled="1", qty_returned="", is_transfer=False,
               is_staff_meal=False, initials="RB")
    out.update(kw)
    return out


class PullData(unittest.TestCase):
    def setUp(self):
        from brigadeos.db import Database
        self.db = Database(":memory:")
        self.db.set_currency("$")
        self.ids = sample_items(self.db)

    def on_hands(self):
        return {i["id"]: i["on_hand"] for i in self.db.list_items()}

    def test_save_and_list_a_line(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_id=self.ids["beef"], qty_pulled="12",
                                       qty_returned="2"))
        rows = db.list_pull_lines(DAY)
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["line_no"], r["item_name"], r["qty_pulled"], r["qty_returned"]),
                         (1, "Sample beef tenderloin", 12.0, 2.0))
        from brigadeos import pulls
        self.assertEqual(pulls.net(r), 10.0)

    def test_log_only_never_changes_on_hand_or_costs(self):
        from brigadeos import costing  # noqa: F401
        db = self.db
        before = self.on_hands()
        items_before = [dict(i) for i in db.list_items()]
        db.save_pull_line(DAY, 1, line(item_id=self.ids["beef"], qty_pulled="12"))
        db.save_pull_line(DAY, 2, line(item_id=self.ids["demi"], unit="qt",
                                       location="House-Made", is_transfer=True))
        db.save_pull_line(DAY, 2, line(item_id=self.ids["demi"], unit="qt", qty_pulled="3"))
        db.delete_pull_line(DAY, 1)
        self.assertEqual(self.on_hands(), before)
        self.assertEqual([dict(i) for i in db.list_items()], items_before)

    def test_partial_case_and_base_unit(self):
        from brigadeos import pulls
        item = self.db.get_item(self.ids["shrimp"])
        self.assertEqual(pulls.unit_choices(item), ["lb", "cs"])
        self.db.save_pull_line(DAY, 3, line(item_id=self.ids["shrimp"], unit="lb",
                                            qty_pulled="4"))
        self.db.save_pull_line(DAY, 4, line(item_id=self.ids["shrimp"], unit="cs",
                                            qty_pulled="0.5"))
        units = [(r["unit"], r["qty_pulled"]) for r in self.db.list_pull_lines(DAY)]
        self.assertEqual(units, [("lb", 4.0), ("cs", 0.5)])

    def test_transfer_and_staff_meal_flags(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_id=self.ids["demi"], unit="qt", is_transfer=True))
        db.save_pull_line(DAY, 2, line(item_id=self.ids["rice"], is_staff_meal=1))
        a, b = db.list_pull_lines(DAY)
        self.assertEqual((a["is_transfer"], a["is_staff_meal"]), (1, 0))
        self.assertEqual((b["is_transfer"], b["is_staff_meal"]), (0, 1))

    def test_edit_replaces_the_same_line(self):
        db = self.db
        db.save_pull_line(DAY, 5, line(item_id=self.ids["oil"], unit="L", qty_pulled="2"))
        db.save_pull_line(DAY, 5, line(item_id=self.ids["oil"], unit="L", qty_pulled="3"))
        rows = db.list_pull_lines(DAY)
        self.assertEqual([(r["line_no"], r["qty_pulled"]) for r in rows], [(5, 3.0)])

    def test_typed_name_links_to_item_and_free_text_is_kept(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_name="  sample PEELED  shrimp ", qty_pulled="1"))
        db.save_pull_line(DAY, 2, line(item_name="Sample handwritten thing", unit="ea"))
        a, b = db.list_pull_lines(DAY)
        self.assertEqual((a["item_id"], a["item_name"]),
                         (self.ids["shrimp"], "Sample peeled shrimp"))
        self.assertEqual((b["item_id"], b["item_name"]), (None, "Sample handwritten thing"))

    def test_friendly_errors(self):
        db = self.db
        bad = [line(item_name=""), line(item_name="Sample x", qty_pulled="", qty_returned=""),
               line(item_name="Sample x", qty_pulled="abc"),
               line(item_name="Sample x", qty_pulled="-2"),
               line(item_name="Sample x", shift="Night"), line(item_name="Sample x", unit="")]
        for data in bad:
            with self.assertRaises(ValueError):
                db.save_pull_line(DAY, 1, data)
        with self.assertRaises(ValueError):
            db.save_pull_line("17/12/2026", 1, line(item_name="Sample x"))
        self.assertEqual(db.list_pull_lines(DAY), [])

    def test_a_return_only_line(self):
        self.db.save_pull_line(DAY, 1, line(item_id=self.ids["beef"], qty_pulled="",
                                            qty_returned="2"))
        from brigadeos import pulls
        self.assertEqual(pulls.net(self.db.list_pull_lines(DAY)[0]), -2.0)

    def test_shift_filter_days_and_next_free_line(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_id=self.ids["beef"]))
        db.save_pull_line(DAY, 2, line(item_id=self.ids["oil"], unit="L", shift="PM"))
        db.save_pull_line("2026-12-18", 1, line(item_id=self.ids["rice"]))
        self.assertEqual(len(db.list_pull_lines(DAY)), 2)
        self.assertEqual([r["line_no"] for r in db.list_pull_lines(DAY, "PM")], [2])
        self.assertEqual([r["line_no"] for r in db.list_pull_lines(DAY, "All")], [1, 2])
        self.assertEqual(db.next_free_pull_line(DAY), 3)
        db.delete_pull_line(DAY, 1)
        self.assertEqual(db.next_free_pull_line(DAY), 1)
        self.assertEqual(len(db.list_pull_lines("2026-12-18")), 1)

    def test_pulled_by_checked_by_per_day(self):
        db = self.db
        self.assertEqual(db.get_pull_day(DAY), {"pulled_by": "", "checked_by": ""})
        db.set_pull_day(DAY, "KP", "RB")
        db.set_pull_day(DAY, checked_by="JM")
        self.assertEqual(db.get_pull_day(DAY), {"pulled_by": "KP", "checked_by": "JM"})
        self.assertEqual(db.get_pull_day("2026-12-18")["pulled_by"], "")

    def test_prefill_storeroom_only_max_24_deleted_items_dropped(self):
        db = self.db
        db.set_pull_prefill([self.ids["wine"], self.ids["beef"], self.ids["beef"]])
        self.assertEqual(db.pull_prefill_ids(), [self.ids["wine"], self.ids["beef"]])
        with self.assertRaises(ValueError):
            db.set_pull_prefill([self.ids["bleach"]])
        many = [db.add_item(dict(area="Dry", description=f"Sample item {n}", unit="lb"))
                for n in range(25)]
        with self.assertRaises(ValueError):
            db.set_pull_prefill(many)
        db.delete_item(self.ids["wine"])
        self.assertEqual(db.pull_prefill_ids(), [self.ids["beef"]])

    def test_deleting_an_item_keeps_the_logged_line(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_id=self.ids["wine"], unit="btl"))
        db.delete_item(self.ids["wine"])
        r = db.list_pull_lines(DAY)[0]
        self.assertEqual(r["item_name"], "Sample house red wine")

    def test_store_items_leave_out_chemical(self):
        from brigadeos import pulls
        names = [i["description"] for i in pulls.store_items(self.db)]
        self.assertNotIn("Sample bleach", names)
        self.assertIn("Sample demi-glace", names)
        self.assertNotIn("Chemical", pulls.STORE_AREAS)

    def test_used_text(self):
        from brigadeos import pulls
        self.assertEqual(pulls.used_text(10), "10 of 24 lines used")
        self.assertEqual(pulls.used_text(26), "26 lines used (the printed sheet has 24)")


class PullMigrationAndBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_older_file_without_the_tables_opens_and_gets_them(self):
        from brigadeos.db import Database
        path = os.path.join(self.tmp, "old.db")
        db = Database(path)
        db.add_item(dict(area="Dry", description="Sample rice", unit="lb", on_hand=4))
        db.conn.executescript("DROP TABLE pull_lines; DROP TABLE pull_days;")
        db.conn.commit()
        db.conn.close()
        db = Database(path)
        tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master")}
        self.assertTrue({"pull_lines", "pull_days"} <= tables)
        self.assertEqual(db.list_items()[0]["on_hand"], 4)
        self.assertEqual(db.list_pull_lines(DAY), [])

    def test_backup_and_restore_carry_the_pulls(self):
        from brigadeos import backup
        from brigadeos.db import Database
        db = Database(os.path.join(self.tmp, "brigadeos.db"))
        db.set_currency("$")
        ids = sample_items(db)
        db.set_pull_prefill([ids["beef"]])
        db.save_pull_line(DAY, 1, line(item_id=ids["beef"], qty_pulled="12"))
        db.set_pull_day(DAY, "KP", "RB")
        f = backup.back_up_now(db, folder=os.path.join(self.tmp, "backups"))
        con = sqlite3.connect(f)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM pull_lines").fetchone()[0], 1)
        con.close()
        db.delete_pull_line(DAY, 1)
        db.set_pull_prefill([])
        db.set_pull_day(DAY, "", "")
        backup.restore(db, f)
        self.assertEqual(len(db.list_pull_lines(DAY)), 1)
        self.assertEqual(db.pull_prefill_ids(), [ids["beef"]])
        self.assertEqual(db.get_pull_day(DAY)["pulled_by"], "KP")

    def test_restoring_an_older_backup_without_the_tables(self):
        from brigadeos import backup
        from brigadeos.db import Database
        old = os.path.join(self.tmp, "older-backup.db")
        o = Database(old)
        o.add_item(dict(area="Dry", description="Sample rice", unit="lb"))
        o.conn.executescript("DROP TABLE pull_lines; DROP TABLE pull_days;")
        o.conn.commit()
        o.conn.close()
        db = Database(os.path.join(self.tmp, "brigadeos.db"))
        db.add_item(dict(area="Dry", description="Sample oil", unit="L"))
        backup.restore(db, old)
        self.assertEqual(db.list_pull_lines(DAY), [])
        db.save_pull_line(DAY, 1, line(item_name="Sample rice"))
        self.assertEqual(len(db.list_pull_lines(DAY)), 1)


class PullPdf(unittest.TestCase):
    def setUp(self):
        from brigadeos.db import Database
        self.db = Database(":memory:")
        self.db.set_currency("$")
        self.db.set_restaurant_name("Sample Kitchen")
        self.ids = sample_items(self.db)
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def text(self, size):
        from brigadeos import pdf
        self.db.set_setting("page_size", size)
        path = os.path.join(self.tmp, f"pull-{size}.pdf")
        pdf.pull_sheet_pdf(self.db, path)
        try:
            out = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True,
                                 text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("pdftotext not available")
        return out

    def test_sheet_has_header_24_lines_prefilled_and_no_prices(self):
        self.db.set_pull_prefill([self.ids["beef"], self.ids["wine"]])
        self.db.save_pull_line(DAY, 1, line(item_id=self.ids["oil"], unit="L"))
        for size in ("Letter", "A4"):
            t = self.text(size)
            for s in ("Sample Kitchen", "Daily Pull Sheet", "Date:", "Shift:", "AM", "PM",
                      "Pulled by:", "Checked by:", "Station", "Location", "Item", "Unit",
                      "Qty Pulled", "Qty Returned", "Initials", "Sample beef tenderloin",
                      "Sample house red wine", "write T in Station", "write SM in Station",
                      "Does not change Inventory on hand"):
                self.assertIn(s, t, (size, s))
            nums = [ln.split()[0] for ln in t.splitlines() if ln.split()]
            self.assertIn("24", nums)
            self.assertNotIn("25", nums)
            self.assertNotIn("$", t)
            self.assertNotIn("Cooked up by", t)
            self.assertNotIn("Grok", t)
            self.assertNotIn("Sample olive oil", t)      # typed-back lines are not printed


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class PullScreen(unittest.TestCase):
    def setUp(self):
        import tkinter
        root = tkinter._default_root
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass
        tkinter._default_root = None
        from brigadeos import ui_common
        from brigadeos.db import Database
        from brigadeos.ui import App
        ui_common.HEADLESS_DIALOGS = True
        self.db = Database(":memory:")
        self.db.set_currency("$")
        self.ids = sample_items(self.db)
        self.app = App(self.db)
        self.app.geometry("1024x768+0+0")
        self.addCleanup(self.stop)
        import time
        for _ in range(300):                   # let start-up show the home screen first
            self.app.update()
            if self.app.current is not None:
                break
            time.sleep(0.01)
        self.app.update()

    def stop(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def open_from_tools(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_pulls import PullSheetScreen
        self.app.show(InventoryScreen)
        self.app.update()
        m = self.app.current.tools_menu
        labels = [m.entrycget(i, "label") for i in range(m.index("end") + 1)]
        self.assertEqual(labels[-2:], ["Daily Pull Sheet...", "Contacts..."])  # 0.3.31
        m.invoke(labels.index("Daily Pull Sheet..."))
        self.app.update()
        self.assertIsInstance(self.app.current, PullSheetScreen)
        return self.app.current

    def test_tools_menu_opens_it_and_back_returns_to_inventory(self):
        from brigadeos.ui import InventoryScreen
        scr = self.open_from_tools()
        scr.back()
        self.app.update()
        self.assertIsInstance(self.app.current, InventoryScreen)

    def test_24_rows_prefill_rows_and_used_count(self):
        self.db.set_pull_prefill([self.ids["beef"], self.ids["wine"]])
        scr = self.open_from_tools()
        scr.set_day(datetime.date(2026, 12, 17))
        kids = scr.tree.get_children()
        self.assertEqual(len(kids), 24)
        self.assertEqual(scr.tree.set(kids[0], "item"), "Sample beef tenderloin")
        self.assertIn("prefill", scr.tree.item(kids[0], "tags"))
        self.assertEqual(scr.used_lab.cget("text"), "0 of 24 lines used")
        headings = [scr.tree.heading(c[0], "text") for c in
                    __import__("brigadeos.ui_pulls", fromlist=["COLS"]).COLS]
        self.assertEqual(headings, ["#", "Shift", "Station", "Location", "Item", "Unit",
                                    "Qty Pulled", "Qty Returned", "Net", "Transfer",
                                    "Staff Meal", "Initials"])

    def test_add_line_from_a_prefilled_row_then_edit_and_delete(self):
        from brigadeos.ui_pulls import PullLineDialog
        self.db.set_pull_prefill([self.ids["shrimp"]])
        scr = self.open_from_tools()
        scr.set_day(datetime.date(2026, 12, 17))
        d = scr.add_line()
        self.assertIsInstance(d, PullLineDialog)
        self.assertEqual(d.line_no, 1)
        self.assertEqual(d.vars["item_name"].get(), "Sample peeled shrimp")
        self.assertEqual(d.vars["location"].get(), "Freezer")
        self.assertEqual(list(d.unit_cb.cget("values")), ["lb", "cs"])
        d.vars["qty_pulled"].set("4")
        d.vars["station"].set("Saute")
        self.assertTrue(d.save())
        self.app.update()
        self.assertEqual(scr.tree.set("L1", "net"), "4")
        self.assertEqual(scr.used_lab.cget("text"), "1 of 24 lines used")
        before = self.db.get_item(self.ids["shrimp"])["on_hand"]
        scr.tree.selection_set("L1")
        d = scr.edit_line()
        d.vars["qty_returned"].set("1")
        d.save()
        self.assertEqual(scr.tree.set("L1", "net"), "3")
        self.assertEqual(self.db.get_item(self.ids["shrimp"])["on_hand"], before)
        scr.tree.selection_set("L1")
        self.assertTrue(scr.delete_line())
        self.assertEqual(self.db.list_pull_lines(DAY), [])

    def test_house_made_item_ticks_transfer_and_error_shows(self):
        scr = self.open_from_tools()
        scr.set_day(datetime.date(2026, 12, 17))
        d = scr.add_line()
        d.vars["item_name"].set("Sample demi-glace")
        d.on_item()
        self.assertTrue(d.transfer_var.get())
        self.assertEqual(d.vars["unit"].get(), "qt")
        self.assertFalse(d.save())                     # no quantity yet
        self.assertIn("Qty Pulled", d.msg.cget("text"))
        d.vars["qty_pulled"].set("2")
        self.assertTrue(d.save())
        self.assertIn("transfer", scr.tree.item("L1", "tags"))
        self.assertEqual(scr.tree.set("L1", "transfer"), "X")

    def test_shift_filter_and_days(self):
        db = self.db
        db.save_pull_line(DAY, 1, line(item_id=self.ids["beef"]))
        db.save_pull_line(DAY, 2, line(item_id=self.ids["oil"], unit="L", shift="PM"))
        scr = self.open_from_tools()
        scr.set_day(datetime.date(2026, 12, 17))
        scr.shift_var.set("PM")
        scr.refresh()
        self.assertEqual(scr.tree.get_children(), ("L2",))
        scr.shift_var.set("All")
        scr.move_day(1)
        self.assertEqual(scr.date_var.get(), "2026-12-18")
        self.assertEqual(scr.used_lab.cget("text"), "0 of 24 lines used")
        scr.move_day(-1)
        self.assertEqual(scr.used_lab.cget("text"), "2 of 24 lines used")
        scr.date_var.set("not a date")
        scr.apply_date()
        self.assertEqual(scr.date_var.get(), "2026-12-17")
        self.assertIn("2026-12-17", scr.status.cget("text"))

    def test_names_save_per_day(self):
        scr = self.open_from_tools()
        scr.set_day(datetime.date(2026, 12, 17))
        scr.pulled_var.set("KP")
        scr.checked_var.set("RB")
        self.assertEqual(self.db.get_pull_day(DAY), {"pulled_by": "KP", "checked_by": "RB"})
        scr.move_day(1)
        self.assertEqual(scr.pulled_var.get(), "")

    def test_prefill_dialog(self):
        from brigadeos.ui_pulls import PrefillDialog
        scr = self.open_from_tools()
        d = scr.open_prefill()
        self.assertIsInstance(d, PrefillDialog)
        labels = d.left.get(0, "end")
        self.assertFalse(any("bleach" in s for s in labels))
        i = d.left_ids.index(self.ids["wine"])
        d.left.selection_set(i)
        d.add()
        i = d.left_ids.index(self.ids["beef"])
        d.left.selection_set(i)
        d.add()
        self.assertTrue(d.save())
        # sorted by storage area (Freezer before Bar, like the Inventory tabs)
        self.assertEqual(self.db.pull_prefill_ids(), [self.ids["beef"], self.ids["wine"]])

    def test_print_buttons_and_pdf(self):
        scr = self.open_from_tools()
        texts = []

        def walk(w):
            for c in w.winfo_children():
                try:
                    texts.append(c.cget("text"))
                except Exception:
                    pass
                walk(c)
        walk(scr)
        for s in ("Print Sheet", "Save PDF\u2026", "+ Add Line", "Edit Line", "Delete Line",
                  "Pre-Filled Lines...", "Planned P&L check (read only)"):
            self.assertIn(s, texts)
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "x.pdf")
        scr.write_pdf(path)
        self.assertTrue(os.path.getsize(path) > 500)


if __name__ == "__main__":
    unittest.main()
