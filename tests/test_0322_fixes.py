"""0.3.22: four small fixes.

1. Meat Cuts column header "Item #" is now "NAMP #" (Beef, Pork, Lamb), and the full row
   under the table uses the same name.
2. Bought As > Purchased Pack: on Windows, Num Lock (key flag 0x8, which means Alt on
   Linux) made a typed letter go into the closed box instead of jumping to the unit.
3. First-time setup opens in the middle of the main window (top-left corner on Windows).
4. create_windows_shortcut.bat puts a Desktop shortcut with the toque icon on Windows.
"""
import os
import sys
import time
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import __version__, ui_common  # noqa: E402
from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402

NUM_LOCK = 0x8          # Windows: Num Lock on. Linux: Alt.
WIN_ALT = 0x20000       # Windows: Alt
CTRL = 0x4


def pump(app, n=5):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def press(app, w, key, state=0):
    w.focus_force()
    app.update()
    w.event_generate(f"<KeyPress-{key}>", state=state)
    app.update()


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


# ======================================================================
class Version(unittest.TestCase):
    def test_version_is_0322(self):
        self.assertTrue(__version__.startswith("0.3."))
        log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
        self.assertIn("## 0.3.22-beta (2026-12-21)", log)
        self.assertLess(log.index("## 0.3.22-beta"), log.index("## 0.3.21-beta"))


@gui
class MeatCutsNampHeader(unittest.TestCase):
    def test_header_says_namp_on_beef_pork_and_lamb(self):
        from brigadeos.ui_conversions import MEAT_COLS, ConversionScreen
        self.assertEqual([c[1] for c in MEAT_COLS][:3], ["Section", "NAMP #", "Product Name"])
        app, db = make_app()
        try:
            app.show(ConversionScreen)
            pump(app, 8)
            cs = app.current
            self.assertIsInstance(cs, ConversionScreen)
            for species in ("Beef", "Pork", "Lamb"):
                tree = cs.meat_trees[species]
                labels = texts(tree.master)
                self.assertIn("NAMP #", labels, species)
                self.assertNotIn("Item #", labels, species)
        finally:
            app.destroy()

    def test_full_row_under_the_table_says_namp(self):
        from brigadeos.ui_conversions import ConversionScreen
        app, db = make_app()
        try:
            app.show(ConversionScreen)
            pump(app, 8)
            cs = app.current
            tree = cs.meat_trees["Lamb"]
            iid = next(i for i in tree.get_children() if tree.set(i, "item") == "208D")
            tree.selection_set(iid)
            pump(app, 4)
            text = cs.tables[str(tree)]["detail"].cget("text")
            self.assertIn("NAMP #: 208D", text)
            self.assertNotIn("Item #", text)
        finally:
            app.destroy()


# ======================================================================
class ShortcutModifier(unittest.TestCase):
    def test_windows_num_lock_is_not_alt(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertFalse(ui_common.shortcut_modifier(SimpleNamespace(state=NUM_LOCK)))
            self.assertFalse(ui_common.shortcut_modifier(SimpleNamespace(state=0)))
            self.assertTrue(ui_common.shortcut_modifier(SimpleNamespace(state=WIN_ALT)))
            self.assertTrue(ui_common.shortcut_modifier(SimpleNamespace(state=CTRL)))
            self.assertTrue(ui_common.shortcut_modifier(SimpleNamespace(state=CTRL | NUM_LOCK)))

    def test_linux_alt_is_still_alt(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertTrue(ui_common.shortcut_modifier(SimpleNamespace(state=NUM_LOCK)))
            self.assertTrue(ui_common.shortcut_modifier(SimpleNamespace(state=CTRL)))
            self.assertFalse(ui_common.shortcut_modifier(SimpleNamespace(state=0)))
            self.assertFalse(ui_common.shortcut_modifier(SimpleNamespace(state=0x10)))  # Num Lock


@gui
class PurchasedPackJumpOnWindows(unittest.TestCase):
    def dialogs(self, app, db):
        from brigadeos.ui import ItemDialog
        item = db.get_item(db.add_item(dict(
            area="Dry", description="Sample flour", unit="kg", on_hand=5,
            pack_count=1, pack_size="cs", case_count=1, price=10)))
        out = []
        for label, it in (("Add", None), ("Edit", item)):
            dlg = ItemDialog(app, "Dry", it, lambda: None)
            app.update()
            out.append((label, dlg))
        return out

    def test_windows_num_lock_closed_box_jumps(self):
        app, db = make_app()
        try:
            with mock.patch.object(sys, "platform", "win32"):
                for label, dlg in self.dialogs(app, db):
                    cb = dlg.pack_cb
                    self.assertEqual(str(cb.cget("state")), "normal", label)
                    cb.set("ea")
                    cb._jump_at = 0
                    press(app, cb, "c", NUM_LOCK)
                    self.assertEqual(cb.get(), "cs", label)
                    press(app, cb, "b", NUM_LOCK | 0x2)      # Num Lock + Caps Lock
                    self.assertEqual(cb.get(), "btl", label)
                    dlg.destroy()
                    app.update()
        finally:
            app.destroy()

    def test_windows_alt_and_ctrl_do_not_jump(self):
        app, db = make_app()
        try:
            with mock.patch.object(sys, "platform", "win32"):
                dlg = self.dialogs(app, db)[0][1]
                cb = dlg.pack_cb
                for state in (WIN_ALT, CTRL):
                    cb.set("ea")
                    cb._jump_at = 0
                    press(app, cb, "c", state)
                    self.assertNotEqual(cb.get(), "cs", hex(state))
        finally:
            app.destroy()

    def test_plain_letter_still_jumps_and_custom_pack_size_still_typed(self):
        app, db = make_app()
        try:
            for label, dlg in self.dialogs(app, db):
                cb = dlg.pack_cb
                cb.set("ea")
                cb._jump_at = 0
                press(app, cb, "c")
                self.assertEqual(cb.get(), "cs", label)
                cb.set("750 mL bottle")
                cb.icursor("end")
                cb._jump_at = 0
                press(app, cb, "s")
                self.assertEqual(cb.get(), "750 mL bottles", label)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_other_add_edit_dropdowns_jump(self):
        """Storage area, On Hand unit, Case Ct unit and Unit Size are pick-only lists."""
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            dlg = ItemDialog(app, "Dry", None, lambda: None)
            app.update()
            boxes = [("area", dlg.area_cb), ("case", dlg.case_cb), ("each", dlg.each_cb)]
            on_hand_unit = [w for w in dlg.par_unit.master.winfo_children()
                            if w.winfo_class() == "TCombobox"]
            self.assertEqual(len(on_hand_unit), 1)
            boxes.append(("on hand unit", on_hand_unit[0]))
            for label, cb in boxes:
                self.assertEqual(str(cb.cget("state")), "readonly", label)
                values = [str(v) for v in cb.cget("values") if str(v)]
                letter = values[-1][0].lower()
                cb.set(values[0] if values[0][0].lower() != letter else "")
                cb._jump_at = 0
                press(app, cb, letter)
                self.assertTrue(cb.get().lower().startswith(letter), (label, cb.get()))
            # Vendor is a type-to-search box on purpose: typing narrows the list.
            self.assertEqual(str(dlg.vendor_cb.cget("state")), "normal")
            self.assertIsNotNone(getattr(dlg.vendor_cb, "_all_labels", None))
        finally:
            app.destroy()


# ======================================================================
@gui
class SetupDialogCentered(unittest.TestCase):
    def open_setup(self, app):
        from brigadeos.ui import SetupDialog
        seen = {}

        def fake_wait(win):
            app.update()
            # wm geometry is the position asked for; winfo adds the Linux title bar offset
            seen["geo"] = win.wm_geometry()
            seen["viewable"] = bool(win.winfo_viewable())
            win.destroy()
        with mock.patch.object(app, "wait_window", fake_wait):
            SetupDialog(app)
        return seen

    def test_setup_opens_in_the_middle_of_the_main_window(self):
        import tkinter as tk
        app, db = make_app("1000x700+120+60")
        try:
            pump(app, 5)
            seen = self.open_setup(app)
            self.assertTrue(seen["viewable"])
            w, rest = seen["geo"].split("x", 1)
            h, x, y = rest.replace("-", "+-").split("+")[0:3]
            w, h, x, y = int(w), int(h), int(x), int(y)
            want_x = app.winfo_rootx() + (app.winfo_width() - w) // 2
            want_y = app.winfo_rooty() + (app.winfo_height() - h) // 2
            self.assertLessEqual(abs(x - want_x), 3, seen["geo"])
            self.assertLessEqual(abs(y - want_y), 3, seen["geo"])
            self.assertGreater(x, 0)
            self.assertGreater(y, 0)
        finally:
            app.destroy()

    def test_center_dialog_uses_the_screen_when_parent_is_hidden(self):
        import tkinter as tk
        app, db = make_app()
        try:
            win = tk.Toplevel(app)
            win.geometry("300x200")
            app.withdraw()
            app.update()
            pos = ui_common.center_dialog(win, app)
            self.assertEqual(pos, ((win.winfo_screenwidth() - 300) // 2,
                                   (win.winfo_screenheight() - 200) // 2))
            app.deiconify()
            win.destroy()
        finally:
            app.destroy()

    def test_center_dialog_keeps_the_dialog_on_screen(self):
        import tkinter as tk
        app, db = make_app()
        try:
            win = tk.Toplevel(app)
            win.geometry("300x200")
            app.update()
            x, y = ui_common.center_dialog(win, app)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + 300, win.winfo_screenwidth())
            self.assertLessEqual(y + 200, win.winfo_screenheight())
            win.destroy()
        finally:
            app.destroy()

    def test_save_and_start_still_saves(self):
        from brigadeos.ui import SetupDialog
        app, db = make_app()
        try:
            def fake_wait(win):
                app.update()
                win.cur.set(win.cur.get())
                win.name.set("Sample Kitchen Two")
                win.save()
            with mock.patch.object(app, "wait_window", fake_wait):
                SetupDialog(app)
            self.assertEqual(db.restaurant_name(), "Sample Kitchen Two")
            self.assertTrue(db.currency())
        finally:
            app.destroy()


# ======================================================================
class WindowsShortcutScript(unittest.TestCase):
    path = os.path.join(ROOT, "create_windows_shortcut.bat")

    def read(self):
        with open(self.path, "rb") as fh:
            return fh.read()

    def test_script_makes_a_desktop_shortcut_with_the_toque_icon(self):
        raw = self.read()
        text = raw.decode("ascii")
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))      # Windows line endings only
        self.assertIn("[Environment]::GetFolderPath('Desktop')", text)
        self.assertIn("'BrigadeOS.lnk'", text)
        self.assertIn("CreateShortcut", text)
        self.assertIn("$s.IconLocation = $env:BOS_ICON + ',0'", text)
        self.assertIn('set "BOS_ICON=%~dp0brigadeos\\assets\\icon\\brigadeos.ico"', text)
        self.assertIn('set "BOS_TARGET=%~dp0run_brigadeos.bat"', text)
        self.assertIn("WScript.Shell", text)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "brigadeos", "assets", "icon",
                                                    "brigadeos.ico")))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "run_brigadeos.bat")))

    def test_script_explains_missing_files_in_plain_words(self):
        text = self.read().decode("ascii")
        self.assertIn("Could not find run_brigadeos.bat", text)
        self.assertIn("Could not find the BrigadeOS icon", text)
        self.assertIn("is now on your Desktop", text)

    def test_readme_and_install_mention_the_shortcut(self):
        for name in ("README.md", "INSTALL.md"):
            text = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn("create_windows_shortcut.bat", text, name)

    def test_app_windows_use_the_ico_on_windows(self):
        import inspect
        from brigadeos import ui
        src = inspect.getsource(ui.App.set_icon)
        self.assertIn('sys.platform.startswith("win")', src)
        self.assertIn("iconbitmap(default=", src)
        self.assertIn("brigadeos.ico", src)


if __name__ == "__main__":
    unittest.main()
