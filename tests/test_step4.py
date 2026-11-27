# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Step 4: vendor case size rounding, and Settings & Backup."""
import datetime
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import backup, orders, pdf, rules
from brigadeos.db import Database


def item(db, **kw):
    d = dict(area="Freezer", description="Chicken thighs", vendor="Sysco", unit="lb",
             on_hand=15, par=20, vendor_case_amount=40, vendor_case_unit="lb")
    d.update(kw)
    return db.get_item(db.add_item(d))


class CaseRounding(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def test_chicken_thigh_example_one_case_of_40_lb(self):
        # par 20 lb, 15 lb on hand -> shortfall 5 lb -> vendor will not break a case -> 1 case
        it = item(self.db)
        plan = rules.order_plan(it)
        self.assertAlmostEqual(plan["shortfall"], 5.0)
        self.assertEqual((plan["qty"], plan["unit"], plan["by_case"]), (1, "case", True))
        self.assertEqual(plan["text"], "1 case (40 lb)")

    def test_metric_example_1_kg_short_of_a_20_kg_case(self):
        it = item(self.db, unit="kg", par=10, on_hand=9, vendor_case_amount=20,
                  vendor_case_unit="kg")
        self.assertEqual(rules.order_plan(it)["text"], "1 case (20 kg)")

    def test_more_than_one_case_and_plural_text(self):
        it = item(self.db, par=100, on_hand=15)       # short 85 lb -> 85/40 = 2.125 -> 3 cases
        plan = rules.order_plan(it)
        self.assertEqual(plan["qty"], 3)
        self.assertEqual(plan["text"], "3 cases (40 lb each)")

    def test_exact_whole_cases_do_not_round_up(self):
        it = item(self.db, par=100, on_hand=20)       # short exactly 80 lb = 2 cases
        self.assertEqual(rules.order_plan(it)["qty"], 2)

    def test_case_in_kg_for_an_item_counted_in_lb(self):
        # 20 kg case = 44.0925 lb. par 100 lb, 10 on hand -> short 90 lb -> 2.04 cases -> 3
        it = item(self.db, par=100, on_hand=10, vendor_case_amount=20, vendor_case_unit="kg")
        self.assertAlmostEqual(rules.case_size_in_item_unit(it), 44.0924524, places=5)
        plan = rules.order_plan(it)
        self.assertEqual(plan["qty"], 3)
        self.assertEqual(plan["text"], "3 cases (20 kg each)")
        # short 44 lb is just under one 20 kg case (44.09 lb) -> 1 case, not 2
        it2 = item(self.db, description="B", par=54, on_hand=10, vendor_case_amount=20,
                   vendor_case_unit="kg")
        self.assertEqual(rules.order_plan(it2)["qty"], 1)

    def test_case_in_lb_for_an_item_counted_in_kg(self):
        # 40 lb case = 18.1437 kg. par 25 kg, 5 on hand -> short 20 kg -> 1.10 cases -> 2
        it = item(self.db, unit="kg", par=25, on_hand=5, vendor_case_amount=40,
                  vendor_case_unit="lb")
        self.assertAlmostEqual(rules.case_size_in_item_unit(it), 18.143695, places=5)
        self.assertEqual(rules.order_plan(it)["qty"], 2)
        # short exactly one case worth in kg is still 1 case
        it2 = item(self.db, description="C", unit="kg", par=18.14369480, on_hand=0,
                   vendor_case_amount=40, vendor_case_unit="lb")
        self.assertEqual(rules.order_plan(it2)["qty"], 1)

    def test_volume_mix_gallons_and_liters(self):
        # item counted in gal, vendor sells 20 L pails (5.283 gal). par 6, have 1 -> short 5 gal
        it = item(self.db, unit="gal", par=6, on_hand=1, vendor_case_amount=20,
                  vendor_case_unit="L")
        self.assertAlmostEqual(rules.case_size_in_item_unit(it), 5.2834410, places=5)
        self.assertEqual(rules.order_plan(it)["qty"], 1)

    def test_blank_case_size_keeps_whole_unit_rounding(self):
        it = item(self.db, vendor_case_amount=None, vendor_case_unit=None, par=20, on_hand=15.5)
        plan = rules.order_plan(it)
        self.assertEqual((plan["qty"], plan["unit"], plan["by_case"]), (5, "lb", False))
        self.assertEqual(plan["text"], "5 lb")

    def test_not_low_means_no_order_even_with_a_case_size(self):
        self.assertIsNone(rules.order_plan(item(self.db, on_hand=20)))
        self.assertIsNone(rules.order_plan(item(self.db, description="NP", par=None)))

    def test_bad_case_sizes_are_refused(self):
        for bad in (dict(vendor_case_amount=0), dict(vendor_case_amount=-5),
                    dict(vendor_case_unit=None),                 # amount but no unit
                    dict(vendor_case_unit="L"),                  # volume for a weight item
                    dict(vendor_case_amount="abc")):
            with self.assertRaises(ValueError, msg=str(bad)):
                item(self.db, **bad)

    def test_house_made_never_keeps_a_case_size(self):
        i = self.db.add_item(dict(area="House-Made", description="Ranch", unit="L",
                                  vendor_case_amount=20, vendor_case_unit="L"))
        got = self.db.get_item(i)
        self.assertIsNone(got["vendor_case_amount"])
        self.assertIsNone(rules.order_plan(got))

    def test_case_size_saved_and_survives_reopen(self):
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        db = Database(path)
        i = item(db)["id"]
        db.close()
        got = Database(path).get_item(i)
        self.assertEqual((got["vendor_case_amount"], got["vendor_case_unit"]), (40.0, "lb"))


class CaseOnSheets(unittest.TestCase):
    def test_order_sheet_and_count_sheet_show_cases(self):
        db = Database(":memory:")
        db.set_restaurant_name("Test Kitchen")
        item(db)
        item(db, description="Flour", unit="each", vendor_case_amount=None,
             vendor_case_unit=None, par=3, on_hand=1, area="Dry")
        (vendor, lines), = orders.order_lines(db)[:1]
        by = {l["description"]: l for l in lines}
        self.assertEqual(by["Chicken thighs"]["qty_text"], "1 case (40 lb)")
        self.assertEqual(by["Chicken thighs"]["qty"], 1)
        self.assertEqual(by["Flour"]["qty_text"], "2 each")
        sheet = dict(orders.count_sheet(db))
        self.assertEqual(sheet["Freezer"][0]["order_text"], "1 case (40 lb)")
        d = tempfile.mkdtemp()
        o = os.path.join(d, "o.pdf")
        pdf.order_sheet_pdf(db, o)
        with open(o, "rb") as f:
            self.assertIn(b"1 case \\(40 lb\\)", f.read())
        c = os.path.join(d, "c.pdf")
        pdf.count_sheet_pdf(db, c)
        with open(c, "rb") as f:
            self.assertIn(b"Order 1 case \\(40 lb\\)", f.read())

    def test_older_step3_file_gets_the_new_columns(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        c.execute("""CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, area TEXT NOT NULL,
            description TEXT NOT NULL, vendor TEXT, on_hand REAL NOT NULL DEFAULT 0,
            unit TEXT NOT NULL, pack_count REAL, pack_size TEXT, purchase_weight REAL,
            weight_unit TEXT, price REAL, net_weight REAL, drained_weight REAL, par REAL,
            yield_pct REAL, cost_per REAL, cost_basis TEXT, allergen INTEGER NOT NULL DEFAULT 0,
            recipe_id INTEGER)""")
        c.execute("INSERT INTO items(area,description,unit) VALUES('Dry','Old flour','kg')")
        c.execute("PRAGMA user_version=3")
        c.commit(); c.close()
        db = Database(path)
        got = db.list_items()[0]
        self.assertEqual(got["description"], "Old flour")
        self.assertIsNone(got["vendor_case_amount"])
        db.update_item(got["id"], dict(got, vendor_case_amount=20, vendor_case_unit="kg"))
        self.assertEqual(db.get_item(got["id"])["vendor_case_amount"], 20.0)


# ----------------------------------------------------------------------
def file_db(name="brigade.db"):
    folder = tempfile.mkdtemp()
    db = Database(os.path.join(folder, name))
    db.set_currency("$")
    return db, folder


NOW = datetime.datetime(2026, 11, 27, 15, 30, 0)


class BackupCreation(unittest.TestCase):
    def test_backup_is_a_dated_complete_copy_in_the_chosen_folder(self):
        db, base = file_db()
        db.add_item(dict(area="Dry", description="Flour", unit="kg", on_hand=3))
        dest_folder = os.path.join(tempfile.mkdtemp(), "usb", "kitchen")     # does not exist yet
        path = backup.back_up_now(db, dest_folder, now=NOW)
        self.assertEqual(os.path.dirname(path), dest_folder)
        self.assertEqual(os.path.basename(path), "BrigadeOS-backup-2026-11-27_153000.db")
        copy = Database(path)
        self.assertEqual([i["description"] for i in copy.list_items()], ["Flour"])
        self.assertEqual(copy.currency(), "$")

    def test_default_folder_is_backups_next_to_the_data_file(self):
        db, base = file_db()
        self.assertEqual(backup.backup_folder(db), os.path.join(base, "backups"))
        path = backup.back_up_now(db, now=NOW)
        self.assertEqual(os.path.dirname(path), os.path.join(base, "backups"))

    def test_picked_folder_can_be_remembered(self):
        db, base = file_db()
        mine = os.path.join(tempfile.mkdtemp(), "mine")
        backup.set_backup_folder(db, mine)
        self.assertEqual(backup.backup_folder(db), mine)
        self.assertEqual(os.path.dirname(backup.back_up_now(db, now=NOW)), mine)

    def test_two_backups_in_the_same_second_never_overwrite(self):
        db, base = file_db()
        a = backup.back_up_now(db, now=NOW)
        b = backup.back_up_now(db, now=NOW)
        self.assertNotEqual(a, b)
        self.assertTrue(os.path.exists(a) and os.path.exists(b))

    def test_memory_data_cannot_be_backed_up(self):
        with self.assertRaises(backup.BackupError):
            backup.back_up_now(Database(":memory:"))

    def test_unusable_folder_gives_a_plain_error(self):
        db, base = file_db()
        blocker = os.path.join(base, "afile")
        open(blocker, "w").close()
        with self.assertRaises(backup.BackupError):
            backup.back_up_now(db, os.path.join(blocker, "sub"), now=NOW)


class BackupReminder(unittest.TestCase):
    def test_last_backup_date_and_seven_day_reminder(self):
        db, _ = file_db()
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        self.assertIsNone(backup.days_since_backup(db, NOW))
        self.assertIn("not made a backup", backup.reminder(db, NOW))
        self.assertEqual(backup.last_backup_text(db), "Never")
        backup.back_up_now(db, now=NOW)
        self.assertIn("2026", backup.last_backup_text(db))
        self.assertEqual(backup.reminder(db, NOW + datetime.timedelta(days=6, hours=23)), "")
        self.assertEqual(backup.days_since_backup(db, NOW + datetime.timedelta(days=3)), 3)
        late = backup.reminder(db, NOW + datetime.timedelta(days=7))
        self.assertIn("7 days", late)
        self.assertIn("10 days", backup.reminder(db, NOW + datetime.timedelta(days=10)))

    def test_no_reminder_for_an_empty_kitchen(self):
        db, _ = file_db()
        self.assertEqual(backup.reminder(db, NOW), "")

    def test_automatic_restore_points_do_not_count_as_a_backup(self):
        db, _ = file_db()
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        backup.auto_snapshot(db, NOW)
        self.assertIsNone(backup.last_backup(db))
        self.assertTrue(backup.reminder(db, NOW))


class RestorePoints(unittest.TestCase):
    def test_one_a_day_and_newest_ten_kept(self):
        db, base = file_db()
        db.add_item(dict(area="Dry", description="Flour", unit="kg"))
        first = backup.auto_snapshot(db, NOW)
        self.assertTrue(os.path.exists(first))
        self.assertIsNone(backup.auto_snapshot(db, NOW + datetime.timedelta(hours=5)))  # same day
        for d in range(1, 14):
            backup.auto_snapshot(db, NOW + datetime.timedelta(days=d))
        snaps = backup.list_snapshots(db)
        self.assertEqual(len(snaps), 10)
        self.assertNotIn(first, snaps)                       # oldest were pruned
        self.assertIn("2026-12-10", os.path.basename(snaps[-1]))

    def test_no_restore_point_for_an_empty_file(self):
        db, _ = file_db()
        self.assertIsNone(backup.auto_snapshot(db, NOW))


class RestoreRoundTrip(unittest.TestCase):
    def kitchen(self):
        db, base = file_db()
        db.set_restaurant_name("Before")
        i = db.add_item(dict(area="Dry", description="Flour", unit="kg", on_hand=3, par=5,
                             vendor="Sysco"))
        r = db.add_recipe("Bread", station="Bakery", menu_price=9)
        db.add_costed_line(r, i, 500, "g")
        db.add_step(r, "Bake", 200, "°C", 30, "minutes")
        return db, base, i, r

    def test_backup_change_restore_brings_everything_back(self):
        db, base, i, r = self.kitchen()
        path = backup.back_up_now(db, now=NOW)
        # change a lot after the backup
        db.set_restaurant_name("After")
        db.set_on_hand(i, 99)
        db.add_item(dict(area="Cold", description="New thing", unit="kg"))
        db.delete_recipe(r)
        backup.restore(db, path, now=NOW)
        self.assertEqual(db.restaurant_name(), "Before")
        self.assertEqual([x["description"] for x in db.list_items()], ["Flour"])
        self.assertEqual(db.get_item(i)["on_hand"], 3.0)
        rec = db.list_recipes()[0]
        self.assertEqual((rec["name"], rec["station"], rec["menu_price"]), ("Bread", "Bakery", 9.0))
        self.assertEqual(len(db.list_lines(rec["id"])), 1)
        self.assertEqual(db.list_steps(rec["id"])[0]["text"], "Bake")
        # the connection still works and keeps saving
        db.add_item(dict(area="Dry", description="Salt", unit="kg"))
        self.assertEqual(len(db.list_items()), 2)

    def test_safety_copy_of_the_current_data_is_saved_first(self):
        db, base, i, r = self.kitchen()
        path = backup.back_up_now(db, now=NOW)
        db.set_restaurant_name("After")
        db.set_on_hand(i, 99)
        safety = backup.restore(db, path, now=NOW + datetime.timedelta(minutes=5))
        self.assertTrue(os.path.basename(safety).startswith("before-restore-"))
        self.assertEqual(os.path.dirname(safety), backup.snapshot_dir(db))
        saved = Database(safety)
        self.assertEqual(saved.restaurant_name(), "After")          # the data as it was
        self.assertEqual(saved.get_item(i)["on_hand"], 99.0)
        # ... so the restore can be undone
        backup.restore(db, safety, now=NOW + datetime.timedelta(minutes=6))
        self.assertEqual(db.get_item(i)["on_hand"], 99.0)

    def test_safety_copies_are_not_pruned_with_the_daily_restore_points(self):
        db, base, i, r = self.kitchen()
        path = backup.back_up_now(db, now=NOW)
        safety = backup.restore(db, path, now=NOW)
        for d in range(1, 15):
            backup.auto_snapshot(db, NOW + datetime.timedelta(days=d))
        self.assertTrue(os.path.exists(safety))

    def test_backup_bookkeeping_survives_a_restore(self):
        db, base, i, r = self.kitchen()
        old = backup.back_up_now(db, now=NOW)
        later = NOW + datetime.timedelta(days=5)
        backup.back_up_now(db, now=later)
        backup.restore(db, old, now=later)
        self.assertEqual(backup.last_backup(db), later)

    def test_restore_checks_the_file_and_changes_nothing_when_it_is_bad(self):
        db, base, i, r = self.kitchen()
        junk = os.path.join(base, "junk.db")
        with open(junk, "w") as f:
            f.write("not a database at all, just some words")
        other = os.path.join(base, "other.db")
        c = sqlite3.connect(other); c.execute("CREATE TABLE x (a)"); c.commit(); c.close()
        newer = os.path.join(base, "newer.db")
        Database(newer).conn.execute("PRAGMA user_version = 99")
        c = sqlite3.connect(newer); c.execute("PRAGMA user_version = 99"); c.commit(); c.close()
        for bad in (junk, other, newer, os.path.join(base, "missing.db"), db.path):
            with self.assertRaises(backup.BackupError, msg=bad):
                backup.restore(db, bad, now=NOW)
        self.assertEqual(db.get_item(i)["on_hand"], 3.0)
        self.assertEqual(db.restaurant_name(), "Before")
        self.assertEqual(os.listdir(backup.snapshot_dir(db)) if
                         os.path.isdir(backup.snapshot_dir(db)) else [], [])   # no safety copy for a bad file

    def test_restoring_an_older_step_file_upgrades_it(self):
        db, base, i, r = self.kitchen()
        old = os.path.join(base, "step1.db")
        c = sqlite3.connect(old)
        c.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        c.execute("""CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, area TEXT NOT NULL,
            description TEXT NOT NULL, vendor TEXT, on_hand REAL NOT NULL DEFAULT 0,
            unit TEXT NOT NULL, pack_count REAL, pack_size TEXT, purchase_weight REAL,
            weight_unit TEXT, price REAL, net_weight REAL, drained_weight REAL, par REAL,
            yield_pct REAL, cost_per REAL, cost_basis TEXT, allergen INTEGER NOT NULL DEFAULT 0)""")
        c.execute("INSERT INTO items(area,description,unit) VALUES('Dry','Step one flour','kg')")
        c.execute("INSERT INTO settings VALUES('currency','$')")
        c.execute("PRAGMA user_version=1"); c.commit(); c.close()
        backup.restore(db, old, now=NOW)
        self.assertEqual([x["description"] for x in db.list_items()], ["Step one flour"])
        self.assertEqual(db.list_recipes(), [])
        db.add_recipe("Works after upgrade")                      # new tables exist
        db.update_item(db.list_items()[0]["id"], dict(db.list_items()[0], vendor_case_amount=20,
                                                      vendor_case_unit="kg"))


class SettingsSaving(unittest.TestCase):
    def test_name_page_size_and_folder_save_and_reload(self):
        db, base = file_db()
        db.set_restaurant_name("  The Pass  ")
        db.set_page_size("Letter")
        mine = os.path.join(base, "mine")
        backup.set_backup_folder(db, mine)
        db.close()
        again = Database(os.path.join(base, "brigade.db"))
        self.assertEqual(again.restaurant_name(), "The Pass")
        self.assertEqual(again.page_size(), "Letter")
        self.assertEqual(backup.backup_folder(again), mine)

    def test_blank_name_means_no_name_line(self):
        db, _ = file_db()
        db.set_restaurant_name("Kitchen")
        db.set_restaurant_name("   ")
        self.assertEqual(db.restaurant_name(), "")

    def test_page_size_defaults_to_a4_and_rejects_others(self):
        db, _ = file_db()
        self.assertEqual(db.page_size(), "A4")
        with self.assertRaises(ValueError):
            db.set_page_size("Legal")

    def test_currency_change_is_saved_and_prices_are_not_converted(self):
        db, base = file_db()
        i = db.add_item(dict(area="Dry", description="Flour", unit="kg", price=10,
                             purchase_weight=1, weight_unit="kg"))
        db.set_currency("€")
        db.close()
        again = Database(os.path.join(base, "brigade.db"))
        self.assertEqual(again.currency(), "€")
        self.assertEqual(again.get_item(i)["price"], 10.0)      # same number, not converted

    def test_empty_backup_folder_is_refused(self):
        db, _ = file_db()
        with self.assertRaises(backup.BackupError):
            backup.set_backup_folder(db, "  ")


if __name__ == "__main__":
    unittest.main(verbosity=2)
