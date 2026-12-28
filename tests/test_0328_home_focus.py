# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Next update: the focused Home button shows a light gray tint instead of the dotted
keyboard-focus outline. Keyboard focus, hover and the other screens stay as they were."""
import os
import shutil
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_031 import HAVE_DISPLAY, make_app  # noqa: E402
from brigadeos.ui import HOME_FOCUS_TINT  # noqa: E402

TINT = (232, 232, 233)        # #E8E8E9, the locked light gray tint
WHITE = (255, 255, 255)
HOVER = (230, 233, 236)       # #E6E9EC, the usual mouse-over color


def _settle(app, n=15):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def _shot(app):
    from PIL import ImageGrab
    return ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).convert("RGB")


def _fill(im, btn):
    """A background pixel inside the button, right of its text."""
    return im.getpixel((btn.winfo_rootx() + btn.winfo_width() - 30,
                        btn.winfo_rooty() + btn.winfo_height() // 2 - 8))


def _black_pixels(im, btn):
    """Black dots of the dotted focus outline inside the button."""
    x0, y0 = btn.winfo_rootx(), btn.winfo_rooty()
    return sum(1 for y in range(y0, y0 + btn.winfo_height())
               for x in range(x0, x0 + btn.winfo_width())
               if im.getpixel((x, y)) == (0, 0, 0))


class HomeFocusTintStyle(unittest.TestCase):
    def test_tint_is_the_locked_light_gray(self):
        self.assertEqual(HOME_FOCUS_TINT.upper(), "#E8E8E9")


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class HomeFocusTint(unittest.TestCase):
    def setUp(self):
        import tkinter
        root = tkinter._default_root
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass
        tkinter._default_root = None
        self.app, self.db = make_app("952x733+0+0")
        # park the mouse away from the buttons so hover does not color one
        self.app.event_generate("<Motion>", warp=True, x=5, y=5)
        _settle(self.app)
        self.home = self.app.current

    def tearDown(self):
        try:
            self.app.destroy()
        except Exception:
            pass

    def test_home_styles_use_the_tint_for_focus(self):
        from tkinter import ttk
        st = ttk.Style(self.app)
        for style in ("Menu.TButton", "MenuWide.TButton"):
            self.assertEqual(st.lookup(style, "focuscolor").upper(), "#E8E8E9", style)
        # other buttons are not changed
        self.assertEqual(st.lookup("TButton", "focuscolor"), "")
        self.assertEqual(st.lookup("Small.TButton", "focuscolor"), "")

    def test_focused_home_button_is_tinted_with_no_dotted_outline(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        home = self.home
        first = home.menu_buttons[0]
        self.assertEqual(self.app.focus_get(), first)
        im = _shot(self.app)
        self.assertEqual(_fill(im, first), TINT)
        self.assertEqual(_black_pixels(im, first), 0)
        for other in home.menu_buttons[1:]:
            self.assertEqual(_fill(im, other), WHITE, other.cget("text"))
        self.assertEqual((first.winfo_width(), first.winfo_height()), (380, 38))

    def test_tint_follows_keyboard_focus_including_wide_button(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        home = self.home
        home.menu_buttons[0].event_generate("<Down>")
        _settle(self.app)
        self.assertEqual(self.app.focus_get(), home.menu_buttons[1])
        im = _shot(self.app)
        self.assertEqual(_fill(im, home.menu_buttons[1]), TINT)
        self.assertEqual(_black_pixels(im, home.menu_buttons[1]), 0)
        self.assertEqual(_fill(im, home.menu_buttons[0]), WHITE)

        wide = home.menu_buttons[-1]
        wide.focus_set()
        _settle(self.app)
        im = _shot(self.app)
        self.assertEqual(_fill(im, wide), TINT)
        self.assertEqual(_black_pixels(im, wide), 0)
        self.assertEqual(_fill(im, home.menu_buttons[1]), WHITE)

    def test_hover_on_an_unfocused_home_button_keeps_its_usual_color(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")
        home = self.home
        other = home.menu_buttons[-2]
        self.assertIsNot(self.app.focus_get(), other)
        x = other.winfo_rootx() + other.winfo_width() - 30
        y = other.winfo_rooty() + other.winfo_height() // 2
        # Move the real pointer onto the button. xdotool uses screen coordinates.
        # Tk's warp uses coordinates relative to the widget that gets the event, so
        # screen coordinates are shifted by the window's place on screen. With a
        # window manager that place is not 0,0 (the frame sits above and beside the
        # window), and the old screen-coordinate warp landed off the button.
        if shutil.which("xdotool"):
            subprocess.run(["xdotool", "mousemove", str(x), str(y)], check=True)
        _settle(self.app)
        if self.app.winfo_pointerxy() != (x, y):
            self.app.event_generate("<Motion>", warp=True,
                                    x=x - self.app.winfo_rootx(),
                                    y=y - self.app.winfo_rooty())
            _settle(self.app)
        self.assertEqual(self.app.winfo_pointerxy(), (x, y))
        self.assertIn("hover", other.state())
        im = _shot(self.app)
        self.assertEqual(_fill(im, other), HOVER)
        self.assertEqual(_fill(im, home.menu_buttons[0]), TINT)
