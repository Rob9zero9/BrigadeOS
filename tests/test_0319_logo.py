"""0.3.19: the "OS" in the home-screen BrigadeOS logo is deep crimson #8B1E2D (was steel gray).

Logo only: red stays off buttons and headers (it already means allergens, low stock, errors).
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


class LogoColorConstant(unittest.TestCase):
    def test_crimson_value(self):
        from brigadeos import ui
        self.assertEqual(ui.LOGO_OS_FG.upper(), "#8B1E2D")


@gui
class HomeLogo(unittest.TestCase):
    def test_home_wordmark_os_is_crimson_and_brigade_stays_charcoal(self):
        from brigadeos import ui, ui_common
        app, db = make_app()
        try:
            home = app.current
            marks = [w for w in home.winfo_children()[0].winfo_children()
                     if isinstance(w, ui.Wordmark)]
            self.assertEqual(len(marks), 1)
            labels = marks[0].winfo_children()
            self.assertEqual([l.cget("text") for l in labels], ["Brigade", "OS"])
            self.assertEqual(labels[0].cget("fg"), ui_common.CHARCOAL)
            self.assertEqual(labels[1].cget("fg").upper(), "#8B1E2D")
        finally:
            app.destroy()

    def test_menu_buttons_not_red(self):
        from brigadeos import ui
        import inspect
        src = inspect.getsource(ui.HomeScreen)
        self.assertNotIn("LOGO_OS_FG", src)    # the crimson lives in the logo only


if __name__ == "__main__":
    unittest.main()
