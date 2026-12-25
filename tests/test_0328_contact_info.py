# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Next update: How to Use BrigadeOS and the README give the bug-report email
brigadeos.app@gmail.com and the project home brigadeos.org, so cooks without a
GitHub account can report bugs or send feedback."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from test_0319_conversions import open_reference, pump  # noqa: E402
from test_032 import gui  # noqa: E402

EMAIL = "brigadeos.app@gmail.com"
DOMAIN = "brigadeos.org"


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


class ContactInfoText(unittest.TestCase):
    def test_help_text_gives_email_and_project_home(self):
        from brigadeos import ui_help
        self.assertIn(EMAIL, ui_help.BUG_REPORT)
        self.assertIn(DOMAIN, ui_help.BUG_REPORT)
        self.assertIn("GitHub account", ui_help.BUG_REPORT)
        self.assertIn("feedback", ui_help.BUG_REPORT)

    def test_readme_gives_email_and_project_home(self):
        readme = read("README.md")
        section = readme.split("## Bug reports", 1)[1].split("\n## ", 1)[0]
        self.assertIn(EMAIL, section)
        self.assertIn(DOMAIN, section)
        self.assertIn("https://brigadeos.org", section)
        self.assertIn("GitHub account", section)

    def test_no_personal_name_in_help_or_readme(self):
        forbidden = ("Der" + "rek").lower()
        for rel in ("brigadeos/ui_help.py", "README.md"):
            self.assertNotIn(forbidden, read(rel).lower(), rel)


@gui
class ContactInfoScreen(unittest.TestCase):
    def test_how_to_use_page_shows_email_and_project_home_near_the_top(self):
        from brigadeos.ui import HomeScreen
        from brigadeos.ui_help import HowToScreen
        app, db, cs = open_reference()
        try:
            app.show(HomeScreen)
            pump(app, 6)
            app.show(HowToScreen)
            pump(app, 10)
            page = app.current.page
            labels = [w for w in page.winfo_children() if w.winfo_class() == "Label"]
            texts = [w.cget("text") for w in labels]
            self.assertIn("Found a bug?", texts)
            lab = next(w for w in labels if EMAIL in w.cget("text"))
            self.assertIn(DOMAIN, lab.cget("text"))
            self.assertTrue(lab.winfo_ismapped())
            self.assertLess(texts.index("Found a bug?"), texts.index("Set it up in this order"))
            # near the top of the page, no scrolling needed
            self.assertLess(lab.winfo_y(), 300)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
