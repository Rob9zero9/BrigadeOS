"""0.3.19: Chef's Notes pad on the Conversion Quick Reference.

Button at the top right of the header; one general pad (not per item); + New note puts a
worded date ("Dec 16, 2026: ") at the top; Search marks every match; it saves itself to the
data file (so it survives a restart and is in every backup); the book tables stay read-only.
"""
import datetime
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_032 import gui  # noqa: E402
from test_0319_conversions import open_reference, pump  # noqa: E402

DAY = datetime.date(2026, 12, 16)


class DateLine(unittest.TestCase):
    def test_worded_month_not_numbers(self):
        from brigadeos.ui_chef_notes import date_line
        self.assertEqual(date_line(DAY), "Dec 16, 2026: ")
        self.assertEqual(date_line(datetime.date(2027, 1, 5)), "Jan 5, 2027: ")
        self.assertRegex(date_line(), r"^[A-Z][a-z]{2} \d{1,2}, \d{4}: $")


class NotesStore(unittest.TestCase):
    def test_saved_in_settings_exactly_as_typed(self):
        from brigadeos.db import Database
        db = Database(":memory:")
        self.assertEqual(db.chef_notes(), "")
        db.set_chef_notes("Dec 16, 2026: line one\n  indented\n")
        self.assertEqual(db.chef_notes(), "Dec 16, 2026: line one\n  indented\n")

    def test_survives_restart_and_is_in_a_backup(self):
        from brigadeos import backup
        from brigadeos.db import Database
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "brigadeos.db")
            db = Database(path)
            db.set_currency("$")
            db.set_chef_notes("Dec 16, 2026: 6 in third pan holds the chili")
            db.conn.close()
            db2 = Database(path)                       # a restart
            self.assertIn("third pan", db2.chef_notes())
            folder = os.path.join(tmp, "backups")
            os.makedirs(folder)
            backup.back_up_now(db2, folder=folder)
            files = [os.path.join(folder, f) for f in os.listdir(folder)]
            self.assertEqual(len(files), 1)
            out = files[0]
            db3 = Database(str(out))
            self.assertIn("third pan", db3.chef_notes())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@gui
class ChefNotesWindow(unittest.TestCase):
    def open_notes(self):
        from brigadeos.ui_chef_notes import open_chef_notes
        app, db, cs = open_reference()
        win = open_chef_notes(app, today=DAY)
        pump(app, 6)
        return app, db, cs, win

    def test_button_is_top_right_of_the_header(self):
        app, db, cs = open_reference()
        try:
            b = cs.notes_button
            self.assertEqual(b.cget("text"), "Chef's Notes\u2026")
            self.assertEqual(b.pack_info()["side"], "right")
            title = [w for w in b.master.winfo_children()
                     if w.winfo_class() == "Label" and "Conversion" in w.cget("text")][0]
            self.assertGreater(b.winfo_rootx(), title.winfo_rootx() + title.winfo_width())
            self.assertLess(abs(b.winfo_rooty() - title.winfo_rooty()), 40)
            win = cs.open_notes()
            pump(app, 4)
            self.assertEqual(win.title(), "Chef's Notes")
            self.assertIs(cs.open_notes(), win)        # one pad, not one per click or item
            win.close()
        finally:
            app.destroy()

    def test_new_note_puts_the_date_at_the_top(self):
        app, db, cs, win = self.open_notes()
        try:
            win.new_note()
            win.text.insert("insert", "Order 109A for Friday")
            self.assertEqual(win.notes_text(), "Dec 16, 2026: Order 109A for Friday")
            win.new_note()
            win.text.insert("insert", "Lamb rack runs small")
            self.assertEqual(win.notes_text(),
                             "Dec 16, 2026: Lamb rack runs small\n\n"
                             "Dec 16, 2026: Order 109A for Friday")
        finally:
            win.close()
            app.destroy()

    def test_autosaves_and_close_saves_the_last_keys(self):
        from brigadeos import ui_chef_notes
        app, db, cs, win = self.open_notes()
        try:
            win.new_note()
            win.text.insert("insert", "Sample note")
            pump(app, 4)
            import time
            time.sleep(ui_chef_notes.SAVE_DELAY_MS / 1000 + 0.2)
            pump(app, 6)
            self.assertEqual(db.chef_notes(), "Dec 16, 2026: Sample note")
            win.text.insert("end", " more")
            win.close()                                # before the timer runs
            self.assertEqual(db.chef_notes(), "Dec 16, 2026: Sample note more")
            win2 = cs.open_notes()                     # opens again with the saved text
            pump(app, 4)
            self.assertEqual(win2.notes_text(), "Dec 16, 2026: Sample note more")
            win2.close()
        finally:
            app.destroy()

    def test_search_marks_every_match_and_steps_through(self):
        app, db, cs, win = self.open_notes()
        try:
            win.text.insert("1.0", "Dec 16, 2026: chili in a third pan\n\nDec 15, 2026: CHILI "
                                   "for the party, 2 full pans")
            win.search_var.set("chili")
            pump(app, 2)
            self.assertEqual(len(win.matches), 2)
            self.assertEqual(len(win.text.tag_ranges("found")), 4)
            self.assertEqual(win.found_lab.cget("text"), "1 of 2 found")
            first = win.text.tag_ranges("current")[0]
            win.next_match()
            self.assertEqual(win.found_lab.cget("text"), "2 of 2 found")
            self.assertNotEqual(str(win.text.tag_ranges("current")[0]), str(first))
            win.next_match()
            self.assertEqual(win.found_lab.cget("text"), "1 of 2 found")
            win.search_var.set("brisket")
            self.assertEqual(win.found_lab.cget("text"), "Not found.")
            self.assertEqual(win.text.tag_ranges("found"), ())
            win.clear_search()
            self.assertEqual(win.found_lab.cget("text"), "")
        finally:
            win.close()
            app.destroy()

    def test_reference_tables_stay_read_only(self):
        from brigadeos import conversions
        before = conversions.MEAT_FILE.read_text(encoding="utf-8")
        app, db, cs, win = self.open_notes()
        try:
            win.new_note()
            win.text.insert("insert", "109A is great")
            win.close()
            self.assertEqual(str(cs.meat_trees["Beef"].cget("selectmode")), "browse")
        finally:
            app.destroy()
        self.assertEqual(conversions.MEAT_FILE.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
