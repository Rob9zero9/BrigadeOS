"""0.3.18 navigation.

Catering keeps its top buttons and gets ONE 'Go to' menu: Recipe Manager, Cost Cards,
Inventory. Inventory Count, Order Sheet, Baker's Percentage and Recipe Book keep their
single 'Home' button and get no menu.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import HAVE_DISPLAY, make_app  # noqa: E402


def walk(w):
    out = [w]
    for c in w.winfo_children():
        out += walk(c)
    return out


@unittest.skipUnless(HAVE_DISPLAY, "no display")
class GoToNavigation(unittest.TestCase):
    def setUp(self):
        self.app, self.db = make_app()

    def tearDown(self):
        self.app.destroy()

    def catering(self):
        from brigadeos.ui_catering import CateringScreen
        self.app.show(CateringScreen); self.app.update()
        return self.app.current

    def top_texts(self, scr, cls):
        top = scr.winfo_children()[0]
        return [c.cget("text") for c in top.winfo_children() if c.winfo_class() == cls]

    def test_catering_keeps_buttons_and_gets_one_go_to(self):
        scr = self.catering()
        buttons = self.top_texts(scr, "TButton")
        self.assertEqual(buttons, ["\u2039 Home", "New Event", "Open\u2026", "Save as Template\u2026",
                                   "Quote PDF\u2026"])
        self.assertEqual(self.top_texts(scr, "TMenubutton"), ["Go to \u25be"])
        labels = [scr.goto_menu.entrycget(i, "label") for i in range(scr.goto_menu.index("end") + 1)]
        self.assertEqual(labels, ["Recipe Manager", "Cost Cards", "Inventory"])

    def test_go_to_opens_each_page_and_saves_first(self):
        from brigadeos.ui import InventoryScreen
        from brigadeos.ui_recipes import RecipeListScreen
        for i, (cls, view) in enumerate(((RecipeListScreen, "recipe"), (RecipeListScreen, "cost"),
                                         (InventoryScreen, None))):
            scr = self.catering()
            scr.set_event_fields(event_name="Sample dinner", customer="Sample client")
            scr.event_texts["dietary"].insert("1.0", "Sample: no nuts")
            self.app.update()
            scr.goto_menu.invoke(i); self.app.update()
            self.assertIsInstance(self.app.current, cls)
            if view:
                self.assertEqual(self.app.current.view, view)
            saved = [self.db.get_event(e["id"]) for e in self.db.list_events(templates=False)]
            hit = [e for e in saved if (e.get("data", e).get("event_name")
                                        if isinstance(e.get("data", e), dict) else "") == "Sample dinner"]
            self.assertTrue(any("Sample dinner" in str(e) for e in saved), saved)
            self.assertTrue(any("no nuts" in str(e) for e in saved), "notes box saved")

    def test_other_pages_have_one_home_and_no_menu(self):
        from brigadeos.ui_bakers import BakersScreen
        from brigadeos.ui_count import CountScreen, OrderScreen
        from brigadeos.ui_recipes import RecipeBookScreen
        for cls in (CountScreen, OrderScreen, BakersScreen, RecipeBookScreen):
            self.app.show(cls); self.app.update()
            scr = self.app.current
            homes = [w for w in walk(scr) if w.winfo_class() == "TButton"
                     and str(w.cget("text")).endswith("Home")]
            self.assertEqual(len(homes), 1, cls.__name__)
            menus = [w for w in walk(scr) if w.winfo_class() == "TMenubutton"
                     and "Go to" in str(w.cget("text"))]
            self.assertEqual(menus, [], cls.__name__)


if __name__ == "__main__":
    unittest.main()
