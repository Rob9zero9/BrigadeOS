"""0.3.20: Chef's Notes restore guard.

If the Chef's Notes pad is open while a backup is restored, closing the pad afterwards used
to save the notes from before the restore over the restored notes. Now a finished restore
closes the open pad without saving and opens it again with the restored notes.
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_032 import gui  # noqa: E402


@gui
class RestoreGuard(unittest.TestCase):
    def start(self):
        from brigadeos import backup
        from brigadeos.db import Database
        from brigadeos.ui import App
        from brigadeos import ui_common
        ui_common.HEADLESS_DIALOGS = True
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = os.path.join(self.tmp, "brigadeos.db")
        db = Database(self.path)
        db.set_currency("$")
        db.set_chef_notes("Sample notes from the backup")
        folder = os.path.join(self.tmp, "backups")
        os.makedirs(folder)
        self.backup_file = backup.back_up_now(db, folder=folder)
        db.set_chef_notes("Sample notes typed later")
        self.app = App(db)
        self.db = db
        self.addCleanup(self.stop)
        import time
        for _ in range(300):                   # let start-up show the home screen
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

    def restore(self):
        from brigadeos import ui_settings
        from brigadeos.ui_settings import SettingsScreen
        self.app.show(SettingsScreen)
        self.app.update()
        with mock.patch.object(ui_settings.messagebox, "askyesno", return_value=True):
            self.app.current.restore_path(self.backup_file)
        self.app.update()

    def test_open_pad_is_reopened_with_the_restored_notes_and_closing_keeps_them(self):
        from brigadeos.ui_chef_notes import open_chef_notes
        self.start()
        win = open_chef_notes(self.app)
        self.app.update()
        win.text.insert("end", " and one more line")
        self.app.update()
        old = win
        self.restore()
        self.assertEqual(self.db.chef_notes(), "Sample notes from the backup")
        self.assertFalse(old.winfo_exists())
        new = self.app.chef_notes_window
        self.assertIsNotNone(new)
        self.assertIsNot(new, old)
        self.assertTrue(new.winfo_exists())
        self.assertEqual(new.notes_text(), "Sample notes from the backup")
        new.close()                      # closing the reopened pad saves the restored notes
        self.app.update()
        self.assertEqual(self.db.chef_notes(), "Sample notes from the backup")

    def test_pad_not_open_stays_closed_and_restore_still_works(self):
        self.start()
        self.restore()
        self.assertEqual(self.db.chef_notes(), "Sample notes from the backup")
        self.assertIsNone(getattr(self.app, "chef_notes_window", None))

    def test_cancelled_restore_leaves_the_open_pad_alone(self):
        from brigadeos import ui_settings
        from brigadeos.ui_chef_notes import open_chef_notes
        from brigadeos.ui_settings import SettingsScreen
        self.start()
        win = open_chef_notes(self.app)
        self.app.update()
        self.app.show(SettingsScreen)
        self.app.update()
        with mock.patch.object(ui_settings.messagebox, "askyesno", return_value=False):
            self.app.current.restore_path(self.backup_file)
        self.app.update()
        self.assertTrue(win.winfo_exists())
        self.assertIs(self.app.chef_notes_window, win)
        self.assertEqual(self.db.chef_notes(), "Sample notes typed later")
