# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""0.3.5-beta: Up/Down move between boxes; closed drop-downs keep their value;
Windows/Mac/Linux launchers; data folder uses Path.home(); the packaged tree
ships no kitchen data and no error log."""
import os
import re
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brigadeos import ui_common  # noqa: E402
from brigadeos.db import default_db_path  # noqa: E402
from test_031 import HAVE_DISPLAY, dialogs, fully_visible, make_app, texts  # noqa: E402
from test_032 import _fresh_tk, _walk, gui  # noqa: E402
from test_034 import HAVE_XDOTOOL, make_real_app, real_keys, seed_items, wait_screen  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

PACK_SKIP_DIR_NAMES = {".git", "__pycache__", ".pytest_cache", "backups", "snapshots"}
PACK_SKIP_SUFFIXES = {".pyc", ".pyo", ".db"}
PACK_SKIP_NAMES = {"error-log.txt"}


def pack_paths(root=ROOT):
    """Files that would be copied into the release zip."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in PACK_SKIP_DIR_NAMES
                       and not d.startswith(".")]
        for name in filenames:
            if name in PACK_SKIP_NAMES or name.endswith(tuple(PACK_SKIP_SUFFIXES)):
                continue
            if name.endswith(".pyc") or name == "error-log.txt":
                continue
            out.append(Path(dirpath) / name)
    return out


@gui
class FieldToFieldArrows(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)

    def test_up_and_down_in_entry_boxes_move_between_fields(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        # Storage area -> Description -> On hand
        area = next(w for w in _walk(dlg) if w.winfo_class() == "TCombobox"
                    and "Dry" in list(w.cget("values") or []))
        area.focus_force(); app.update()
        self.assertEqual(dlg.v["area"].get(), "Dry")
        area.event_generate("<Down>"); app.update()
        self.assertEqual(dlg.v["area"].get(), "Dry")
        desc = app.focus_get()
        self.assertEqual(desc.winfo_class(), "TEntry")
        desc.event_generate("<Down>"); app.update()
        on_hand = app.focus_get()
        self.assertEqual(on_hand.winfo_class(), "TEntry")
        self.assertIsNot(on_hand, desc)
        on_hand.event_generate("<Up>"); app.update()
        self.assertIs(app.focus_get(), desc)
        app.destroy()

    def test_alt_down_opens_a_closed_drop_down_without_changing_the_value(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        area = next(w for w in _walk(dlg) if w.winfo_class() == "TCombobox"
                    and "Dry" in list(w.cget("values") or []))
        area.focus_force(); app.update()
        self.assertEqual(area.get(), "Dry")
        area.event_generate("<Alt-Down>"); app.update()
        pop, _lb = ui_common._combo_popdown(area)
        self.assertTrue(pop and int(area.tk.call("winfo", "ismapped", pop)))
        self.assertEqual(area.get(), "Dry")
        area.tk.call("ttk::combobox::Unpost", str(area)); app.update()
        app.destroy()

    def test_open_list_still_picks_with_enter(self):
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        ItemDialog(app, "Dry", None, lambda: None); app.update()
        dlg = dialogs(app)[0]
        area = next(w for w in _walk(dlg) if w.winfo_class() == "TCombobox"
                    and "Dry" in list(w.cget("values") or []))
        area.set("Dry"); area.focus_force(); app.update()
        area.tk.call("ttk::combobox::Post", str(area)); app.update()
        area.event_generate("<Down>"); app.update()
        self.assertEqual(area.get(), "Dry")  # not until Enter
        area.event_generate("<Return>"); app.update()
        self.assertEqual(area.get(), "Cold")
        app.destroy()

    def test_settings_and_dish_header_arrows_move_between_boxes(self):
        from brigadeos.ui_recipes import DishScreen
        from brigadeos.ui_settings import SettingsScreen
        app, db = make_app()
        app.show(SettingsScreen); app.update()
        fields = [w for w in _walk(app.current)
                  if w.winfo_class() in ("TEntry", "Entry", "TCombobox")
                  and w.winfo_viewable() and str(w.cget("state")) != "disabled"]
        self.assertGreaterEqual(len(fields), 2)
        fields[0].focus_force(); app.update()
        fields[0].event_generate("<Down>"); app.update()
        self.assertIsNot(app.focus_get(), fields[0])
        self.assertIn(app.focus_get().winfo_class(), ("TEntry", "Entry", "TCombobox"))

        rid = db.add_recipe("Soup")
        app.show(DishScreen, rid, "recipe"); app.update()
        header = [w for w in _walk(app.current)
                  if w.winfo_class() in ("TEntry", "Entry", "TCombobox")
                  and w.winfo_viewable() and str(w.cget("state")) != "disabled"]
        self.assertGreaterEqual(len(header), 2)
        header[0].focus_force(); app.update()
        before = header[0].get() if header[0].winfo_class() == "TCombobox" else None
        header[0].event_generate("<Down>"); app.update()
        self.assertIsNot(app.focus_get(), header[0])
        if before is not None:
            self.assertEqual(header[0].get(), before)
        app.destroy()


@gui
class RealFieldArrows(unittest.TestCase):
    def setUp(self):
        _fresh_tk(self)
        if not HAVE_XDOTOOL:
            self.skipTest("xdotool or display missing")

    def test_real_keys_move_between_add_item_boxes_and_do_not_change_units(self):
        from brigadeos.ui import ItemDialog
        app, db = make_real_app()
        ItemDialog(app, "Dry", None, lambda: None)
        app.update(); time.sleep(0.45); app.update()
        dlg = dialogs(app)[0]
        self.assertEqual(dlg.v["area"].get(), "Dry")
        start = app.focus_get()
        self.assertEqual(start.winfo_class(), "TCombobox")
        real_keys(app, "Down", pause=0.3)
        self.assertEqual(dlg.v["area"].get(), "Dry")
        desc = app.focus_get()
        self.assertEqual(desc.winfo_class(), "TEntry")
        # 0.3.9: Allergens (a box and its Big 9 list) comes right after Description
        real_keys(app, "Down", pause=0.3)
        self.assertIs(app.focus_get(), dlg.allergen_entry)
        real_keys(app, "Down", pause=0.3)
        on_hand = app.focus_get()
        self.assertEqual(on_hand.winfo_class(), "TEntry")
        real_keys(app, "Down", pause=0.3)
        unit = app.focus_get()
        self.assertEqual(unit.winfo_class(), "TCombobox")
        was = unit.get()
        real_keys(app, "Down", pause=0.3)
        self.assertEqual(unit.get(), was)
        self.assertIsNot(app.focus_get(), unit)
        app.destroy()

    def test_real_keys_on_an_open_storage_area_list_still_pick(self):
        from brigadeos.ui import ItemDialog
        app, db = make_real_app()
        ItemDialog(app, "Dry", None, lambda: None)
        app.update(); time.sleep(0.45); app.update()
        dlg = dialogs(app)[0]
        area = app.focus_get()
        self.assertEqual(area.get(), "Dry")
        real_keys(app, "F4", pause=0.35)
        pop, _lb = ui_common._combo_popdown(area)
        self.assertTrue(pop and int(area.tk.call("winfo", "ismapped", pop)))
        self.assertEqual(area.get(), "Dry")
        real_keys(app, "Down", pause=0.3)
        self.assertEqual(area.get(), "Dry")
        real_keys(app, "Return", pause=0.3)
        self.assertEqual(area.get(), "Cold")
        app.destroy()

    def test_add_ingredient_and_edit_item_still_fit_1024x768(self):
        from brigadeos.ui import ItemDialog
        from brigadeos.ui_recipes import DishScreen, IngredientDialog
        app, db = make_app("1024x768+0+0")
        seed_items(db)
        r = db.add_recipe("Salad")
        iid = db.list_items()[0]["id"]
        app.show(DishScreen, r, "recipe"); app.update()
        IngredientDialog(app.current, None); app.update()
        dlg = dialogs(app)[0]
        dlg.geometry("+40+80"); app.update()
        self.assertLessEqual(dlg.winfo_width(), 1024)
        self.assertLessEqual(dlg.winfo_height(), 700)
        self.assertTrue(fully_visible(app, dlg.item_cb), "item picker")
        dlg.destroy()
        ItemDialog(app, "Dry", db.get_item(iid), lambda: None); app.update()
        idlg = dialogs(app)[0]
        idlg.geometry("+20+10"); app.update()
        self.assertLessEqual(idlg.winfo_width(), 1024)
        self.assertLessEqual(idlg.winfo_height(), 768)
        app.destroy()


class LaunchersPathDocsAndPack(unittest.TestCase):
    def test_launchers_exist_and_bat_explains_how_to_install_python(self):
        bat = (ROOT / "run_brigadeos.bat").read_text(encoding="utf-8", errors="replace")
        command = (ROOT / "run_brigadeos.command").read_text(encoding="utf-8")
        sh = (ROOT / "run_brigadeos.sh").read_text(encoding="utf-8")
        self.assertIn("https://www.python.org/downloads/", bat)
        self.assertIn("Add python.exe to PATH", bat)
        self.assertTrue("py" in bat and "python" in bat)
        self.assertIn("tcl/tk", bat)
        self.assertTrue(command.startswith("#!/bin/sh"))
        self.assertIn("python3 run_brigadeos.pyw", command)
        self.assertIn("https://www.python.org/downloads/", command)
        self.assertIn("python3 run_brigadeos.pyw", sh)
        for name in ("run_brigadeos.sh", "run_brigadeos.command", "run_brigadeos.pyw"):
            mode = (ROOT / name).stat().st_mode
            self.assertTrue(mode & stat.S_IXUSR, name)

    def test_default_db_path_uses_path_home(self):
        home = Path("/tmp/brigadeos-home-test")
        with mock.patch("brigadeos.db.Path.home", return_value=home):
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("BRIGADEOS_DB", None)
                got = default_db_path()
        self.assertEqual(got, str(home / "BrigadeOS" / "brigadeos.db"))
        os.environ["BRIGADEOS_DB"] = "/tmp/custom.db"
        try:
            self.assertEqual(default_db_path(), "/tmp/custom.db")
        finally:
            del os.environ["BRIGADEOS_DB"]

    def test_version_is_0_3_5_beta_and_docs_cover_getting_started(self):
        # 0.3.6: the version itself is checked in test_036; the changelog keeps 0.3.5-beta.
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        install = (ROOT / "INSTALL.md").read_text(encoding="utf-8")
        self.assertIn("0.3.5-beta", changelog)
        for text, name in ((readme, "README"), (install, "INSTALL")):
            self.assertIn("Getting started on Windows, Mac, Linux", text, name)
            self.assertIn("run_brigadeos.bat", text, name)
            self.assertIn("run_brigadeos.command", text, name)
            self.assertIn("run_brigadeos.sh", text, name)
            self.assertIn("Add python.exe to PATH", text, name)
            self.assertIn("https://www.python.org/downloads/", text, name)

    def test_tutorial_explains_arrows_between_boxes(self):
        from brigadeos.ui_help import HowToScreen
        app, db = make_app()
        app.show(HowToScreen); app.update()
        t = " ".join(texts(app.current))
        for needle in ("Up and Down move between boxes", "Tab and Shift+Tab",
                       "closed drop-down", "Alt+Down", "F4"):
            self.assertIn(needle, t, needle)
        app.destroy()

    def test_packaged_tree_has_no_kitchen_data_or_error_log_or_personal_data(self):
        files = pack_paths()
        names = [p.name for p in files]
        self.assertIn("run_brigadeos.bat", names)
        self.assertIn("run_brigadeos.command", names)
        self.assertIn("run_brigadeos.sh", names)
        self.assertIn("INSTALL.md", names)
        self.assertIn("LICENSE", names)
        rels = [p.relative_to(ROOT).as_posix() for p in files]
        for rel, path in zip(rels, files):
            self.assertFalse(rel.endswith(".db"), rel)
            self.assertNotEqual(path.name, "error-log.txt")
            self.assertFalse(rel.startswith(".git/"), rel)
        # no email addresses or obvious secrets in the files we would ship
        email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
        allowed = ("python.org", "gnu.org", "fsf.org", "www.gnu.org")
        for path in files:
            if path.suffix.lower() not in {".py", ".md", ".txt", ".sh", ".bat",
                                           ".command", ".pyw", ".desktop"}:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue
            for match in email.findall(text):
                host = match.split("@", 1)[1].lower()
                self.assertTrue(any(host.endswith(a) for a in allowed),
                                f"unexpected email {match} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
