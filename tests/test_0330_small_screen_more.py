"""0.3.30: seven more small-screen cut-offs found by the small-screen sweep.

Each test opens the screen at the size where the problem showed:
1024x768 at normal scaling, or the Windows 125% simulation (1366x728 window,
Tk scaling 1.25 x 96/72, Selawik font in place of Segoe UI)."""
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import make_app
from test_033 import ciabatta
from test_0314 import gui_class


def pump(app, n=10, pause=0.03):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def label_starting(root, prefix):
    for w in walk(root):
        if w.winfo_class() == "Label" and str(w.cget("text")).startswith(prefix):
            return w
    raise AssertionError("no label starting %r" % prefix)


class ScreenCase(unittest.TestCase):
    MODE = "1024"

    def setUp(self):
        from brigadeos import ui
        original = ui.pick_font
        if self.MODE == "win125":
            scale, font_name, size = 1.25 * 96 / 72, "Selawik", "1366x728"
        else:
            scale, font_name, size = 96 / 72, "DejaVu Sans", "1024x768"
        self.size = size

        def font(root):
            import tkinter.font as tkfont
            families = set(tkfont.families(root))
            # Tk keeps the scaling per display for the whole process, so remember it
            # and put it back afterwards (otherwise later tests run at 125%).
            self._orig_scale = float(root.tk.call("tk", "scaling"))
            root.tk.call("tk", "scaling", scale)
            return font_name if font_name in families else original(root)

        patcher = mock.patch.object(ui, "pick_font", side_effect=font)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.app, self.db = make_app(size + "+0+0")
        self.addCleanup(self.app.destroy)
        self.addCleanup(self.restore_scaling)    # runs before destroy

    def restore_scaling(self):
        if getattr(self, "_orig_scale", None) is not None:
            self.app.tk.call("tk", "scaling", self._orig_scale)

    def show(self, cls, *a):
        self.app.show(cls, *a)
        self.app.geometry(self.size + "+0+0")
        pump(self.app)
        return self.app.current

    def box(self, w):
        """Widget rectangle relative to the app window: left, top, right, bottom."""
        x = w.winfo_rootx() - self.app.winfo_rootx()
        y = w.winfo_rooty() - self.app.winfo_rooty()
        return x, y, x + w.winfo_width(), y + w.winfo_height()

    def assert_inside_window(self, w, name):
        self.assertTrue(w.winfo_ismapped(), name + " is not shown")
        _l, t, r, b = self.box(w)
        self.assertGreaterEqual(t, -1, name + " is above the window")
        self.assertLessEqual(r, self.app.winfo_width() + 1, name + " runs off the right edge")
        self.assertLessEqual(b, self.app.winfo_height() + 1, name + " runs below the window")

    def check_nutrition_headings(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos.ui_nutrition import NutritionScreen, COLUMNS
        s = self.show(NutritionScreen)
        tree = s.tree
        spec = ttk.Style(tree).lookup("Treeview.Heading", "font")
        font = tkfont.Font(root=tree, font=spec) if spec else tkfont.nametofont("TkHeadingFont")
        total = 0
        for cid, heading, _w, _a in COLUMNS:
            width = int(tree.column(cid, "width"))
            total += width
            self.assertGreaterEqual(width, font.measure(heading) + 8,
                                    "heading %r is cut short" % heading)
        # Every column, including Carbs and Sodium, is on screen (no sideways scroll needed).
        self.assertLessEqual(total, tree.winfo_width() + 2, "nutrient columns run off the table")
        first, last = tree.xview()
        self.assertLessEqual(first, 0.001)
        self.assertGreaterEqual(last, 0.995)  # rounding leaves a hair under 1.0


@gui_class
class Nutrition1024(ScreenCase):
    MODE = "1024"

    def test_nutrition_columns_and_headings_fit_1024(self):
        self.check_nutrition_headings()


@gui_class
class NutritionWin125(ScreenCase):
    MODE = "win125"

    def test_nutrition_headings_fit_windows_125(self):
        self.check_nutrition_headings()


@gui_class
class PLNav1024(ScreenCase):
    MODE = "1024"

    def test_pl_prev_next_reachable_in_week_quarter_year_at_1024(self):
        from brigadeos.ui_pl import PLScreen
        for key in ("week", "quarter", "year", "month"):
            s = self.show(PLScreen)
            s.set_period_type(key)
            pump(self.app)
            nav = s.period_lbl.master
            with self.subTest(period=key):
                for b in nav.winfo_children():
                    text = str(b.cget("text")) if "text" in b.keys() else ""
                    self.assert_inside_window(b, "%s %r" % (key, text or "period label"))
                    if b.winfo_class() in ("TButton", "Button"):
                        self.assertGreaterEqual(b.winfo_width(), b.winfo_reqwidth() - 2,
                                                "%s %r is squeezed" % (key, text))
                lbl = s.period_lbl
                self.assertGreaterEqual(lbl.winfo_width(), lbl.winfo_reqwidth() - 1,
                                        "%s period label is cut" % key)


@gui_class
class CateringTitle1024(ScreenCase):
    MODE = "1024"

    def test_catering_event_name_keeps_its_start_at_1024(self):
        from brigadeos.ui_catering import CateringScreen
        self.db.save_event({"event_name": "Sample wedding dinner", "guest_count": 80})
        s = self.show(CateringScreen)
        lab = s.title_lab
        shown = str(lab.cget("text"))
        self.assertTrue(shown.startswith("Sample"), "event name lost its start: %r" % shown)
        self.assert_inside_window(lab, "event name")
        import tkinter.font as tkfont
        font = tkfont.Font(root=lab, font=lab.cget("font"))
        self.assertLessEqual(font.measure(shown), lab.winfo_width(), "event name text is clipped")
        # Wide window: the full name shows again.
        self.app.geometry("1366x768+0+0")
        pump(self.app)
        self.assertEqual(str(lab.cget("text")), "Sample wedding dinner")


@gui_class
class CostCardNoteWin125(ScreenCase):
    MODE = "win125"

    def test_cost_card_note_can_be_read_in_full_windows_125(self):
        from brigadeos.ui_recipes import DishScreen
        rid, _main = ciabatta(self.db)
        s = self.show(DishScreen, rid, "cost")
        note = label_starting(s.cost_panel, "Unit Cost is the EP cost")
        c = s.cost_canvas
        if c.yview()[1] < 0.999:
            c.yview_moveto(1)
            pump(self.app)
        # Once scrolled into view, the note itself is not squeezed shorter than its text.
        self.assertGreaterEqual(note.winfo_height(), note.winfo_reqheight() - 1,
                                "cost note is squeezed")
        if self.box(note)[3] > self.box(c)[3] + 1:
            # Below the panel: the panel must scroll, and scrolling to the end shows it.
            self.assertLess(c.yview()[1], 0.999, "cost panel does not scroll")
            c.yview_moveto(1)
            pump(self.app)
        top, bottom = self.box(note)[1], self.box(note)[3]
        self.assertGreaterEqual(top, self.box(c)[1] - 1, "cost note above the panel")
        self.assertLessEqual(bottom, self.box(c)[3] + 1, "cost note still hidden")
        self.assert_inside_window(note, "cost note")


@gui_class
class CateringBalanceWin125(ScreenCase):
    MODE = "win125"

    def test_catering_balance_due_visible_windows_125(self):
        from brigadeos.ui_catering import CateringScreen
        from brigadeos.ui_recipes import DishScreen
        self.db.save_event({"event_name": "Sample wedding dinner", "guest_count": 80})
        # Visit a Cost Card first: the totals box is then drawn late, which used to
        # leave the fit undone and Balance due cut off.
        rid, _main = ciabatta(self.db)
        self.show(DishScreen, rid, "cost")
        s = self.show(CateringScreen)
        s.nb.select(s.card_tab)
        pump(self.app, 20)
        for key in ("deposit", "balance"):
            if key in s.tot:
                self.assert_inside_window(s.tot[key], key)
        self.assert_inside_window(s.tot["balance"], "Balance due")
        lab = label_starting(s.card_tab, "Balance due")
        self.assert_inside_window(lab, "Balance due label")


@gui_class
class SettingsWin125(ScreenCase):
    MODE = "win125"

    def test_settings_bottom_reachable_windows_125(self):
        from brigadeos.ui_settings import SettingsScreen
        s = self.show(SettingsScreen)
        c = s.settings_canvas
        labels = [label_starting(s, p) for p in
                  ("Metric by default", "All changes save as you make them.", "Cooked up by")]
        if any(self.box(w)[3] > self.app.winfo_height() + 1 for w in labels):
            self.assertLess(c.yview()[1], 0.999, "Settings does not scroll")
            bars = [w for w in c.master.winfo_children()
                    if w.winfo_class() == "TScrollbar" and w.winfo_ismapped()]
            self.assertTrue(bars, "no Settings scroll bar")
            c.yview_moveto(1)
            pump(self.app)
        for w in labels:
            self.assert_inside_window(w, str(w.cget("text"))[:25])
