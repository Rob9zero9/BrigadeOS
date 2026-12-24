# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.27-beta: Catering Client Menu tab and takeaway PDF with per-serving macros."""
import os
import subprocess
import tempfile
import unittest

import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from brigadeos import __version__, catering, pdf  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from test_031 import fully_visible, make_app  # noqa: E402
from test_032 import _walk  # noqa: E402
from test_0314 import gui_class  # noqa: E402


def pdf_text(path):
    return subprocess.check_output(["pdftotext", path, "-"], text=True)


def mem():
    db = Database(":memory:")
    db.set_currency("$")
    db.set_setting("restaurant_name", "Sample Kitchen")
    db.set_setting("business_contact", "555-0100  ·  Sample City")
    return db


def add_item_with_label(db, name, cost=2.0, unit="lb", kcal=200, protein=20, fat=10,
                        carbs=5, sodium=150):
    iid = db.add_item({
        "area": "Dry",
        "description": name,
        "unit": unit,
        "price": cost,
        "yield_pct": 100,
    })
    if kcal is not None:
        db.set_item_label_nutrition(
            iid, "weight", "100 g", 100.0, "g",
            kcal, protein, fat, carbs, sodium,
            kcal, protein, fat, carbs, sodium,
            basis="100g",
        )
    return iid


def add_recipe(db, name, portions, lines):
    """lines: list of (item_id, amount, unit)."""
    rid = db.add_recipe(name, portions=portions, section="Mains")
    for iid, amt, unit in lines:
        db.add_costed_line(rid, iid, amt, unit)
    return rid


def seed_sample_recipes(db):
    """Create a complete dish, an incomplete dish (1 linked + 1 unlinked), and a fully unlinked dish."""
    beef = add_item_with_label(db, "Sample Beef", cost=6.0, unit="lb",
                               kcal=250, protein=26.0, fat=15.0, carbs=0.0, sodium=75)
    potato = add_item_with_label(db, "Sample Potato", cost=1.0, unit="lb",
                                 kcal=80, protein=2.0, fat=0.1, carbs=18.0, sodium=10)
    butter = add_item_with_label(db, "Sample Butter", cost=4.0, unit="lb",
                                 kcal=717, protein=0.9, fat=81.0, carbs=0.1, sodium=11)
    unlinked_almonds = add_item_with_label(db, "Sample Almonds", cost=8.0, unit="lb", kcal=None)
    unlinked_beans = add_item_with_label(db, "Sample Green Beans Raw", cost=2.0, unit="lb", kcal=None)

    meatloaf = add_recipe(db, "Sample Classic Meatloaf", 4, [(beef, 800, "g")])
    mash = add_recipe(db, "Sample Mash", 4, [(potato, 800, "g"), (butter, 100, "g")])
    # Incomplete: butter is linked, almonds are NOT linked
    green_beans = add_recipe(db, "Sample Green Beans", 4,
                             [(butter, 40, "g"), (unlinked_almonds, 60, "g")])
    # Fully unlinked: no ingredient has nutrition
    plain_beans = add_recipe(db, "Sample Plain Beans", 4, [(unlinked_beans, 400, "g")])
    return {
        "meatloaf": meatloaf,
        "mash": mash,
        "green_beans": green_beans,
        "plain_beans": plain_beans,
    }


def make_saved_template(db, name, recipe_id, headcount=50):
    ev = catering.new_event("$")
    ev["event_name"] = name
    ev["headcount"] = headcount
    ev["q_pct"] = 8.0
    ev["fc_pct"] = 32.0
    ev["step"] = 0.50
    ev["lines"] = [
        catering.new_line("recipe", ref_id=recipe_id, name="Sample Classic Meatloaf",
                          mode="per_guest", qty=1.0, billing="included"),
    ]
    tid = db.save_event(ev, is_template=True)
    return tid, catering.compute(db, ev)["price_pp"]


class ClientMenuLogicAndStorage(unittest.TestCase):
    def test_multiple_sheets_persist_across_restart(self):
        path = os.path.join(tempfile.mkdtemp(), "kitchen.db")
        db = Database(path)
        s1 = db.add_client_menu("Sample Catering Menu", {
            "menus": [catering.new_client_menu_section("Rob's Menu")]
        })
        s2 = db.add_client_menu("Holiday Menu", catering.new_client_menu_data())
        db.update_client_menu(s2, name="Winter Holiday Menu")
        db.close()

        db = Database(path)
        sheets = db.list_client_menus()
        self.assertEqual([s["name"] for s in sheets],
                         ["Sample Catering Menu", "Winter Holiday Menu"])
        self.assertEqual(db.get_client_menu(s1)["data"]["menus"][0]["name"], "Rob's Menu")
        db.delete_client_menu(s2)
        self.assertEqual([s["id"] for s in db.list_client_menus()], [s1])
        db.close()

    def test_nutrition_complete_vs_incomplete_blank_on_printout(self):
        db = mem()
        r = seed_sample_recipes(db)

        # Complete dish: 800g beef / 4 portions = 200g/portion -> 500 kcal, 52.0g P, 30.0g F, 0g C, 150mg Na
        comp = catering.client_menu_dish_nutrition(db, {"recipe_id": r["meatloaf"]})
        self.assertTrue(comp["complete"])
        self.assertFalse(comp["incomplete"])
        self.assertEqual(comp["editor_cells"], ("500", "52.0", "30.0", "0", "150"))
        self.assertEqual(comp["print_cells"], ("500 kcal", "52.0 g", "30.0 g", "0 g", "150 mg"))

        # Incomplete dish (partial): editor flags with '*', printout is ALL BLANK
        inc = catering.client_menu_dish_nutrition(db, {"recipe_id": r["green_beans"]})
        self.assertFalse(inc["complete"])
        self.assertTrue(inc["incomplete"])
        self.assertTrue(all("*" in c for c in inc["editor_cells"]))
        self.assertEqual(inc["print_cells"], ("", "", "", "", ""))

        # Fully unlinked dish: editor flags with '—*', printout is ALL BLANK
        unl = catering.client_menu_dish_nutrition(db, {"recipe_id": r["plain_beans"]})
        self.assertFalse(unl["complete"])
        self.assertTrue(unl["incomplete"])
        self.assertEqual(unl["editor_cells"], ("—*", "—*", "—*", "—*", "—*"))
        self.assertEqual(unl["print_cells"], ("", "", "", "", ""))

        # No recipe linked: both blank
        none_info = catering.client_menu_dish_nutrition(db, {"recipe_id": None})
        self.assertFalse(none_info["complete"])
        self.assertEqual(none_info["print_cells"], ("", "", "", "", ""))

    def test_template_price_pp(self):
        db = mem()
        r = seed_sample_recipes(db)
        tid, expected_pp = make_saved_template(db, "Sample Menu 1", r["meatloaf"])
        self.assertGreater(expected_pp, 0)
        self.assertEqual(catering.template_price_pp(db, tid), expected_pp)
        self.assertIsNone(catering.template_price_pp(db, 999999))

    def test_printed_pdf_rules_and_quote_stays_contract(self):
        db = mem()
        r = seed_sample_recipes(db)
        long_desc = (
            "Sample Classic Meatloaf - Sample grass-fed beef minced and seasoned with "
            "onions, garlic and herbs, served with Sample pan gravy."
        )
        sheet = {
            "name": "Sample Catering Menu",
            "data": {
                "menus": [
                    {
                        "name": "Rob's Menu",
                        "price": 19.50,
                        "price_source": "template",
                        "template_id": 1,
                        "template_name": "Sample Menu 1",
                        "dishes": [
                            {"recipe_id": r["meatloaf"], "text": long_desc},
                            {"recipe_id": r["green_beans"],
                             "text": "Sample Green Beans - Sample green beans with butter and toasted almonds."},
                        ],
                    },
                    {
                        "name": "Menu 2",
                        "price": 24.00,
                        "price_source": "typed",
                        "template_id": None,
                        "template_name": "",
                        "dishes": [
                            {"recipe_id": r["mash"], "text": "Sample Mash - Creamy potatoes."},
                        ],
                    },
                ],
            },
        }
        tmp = tempfile.mkdtemp()
        cm_path = os.path.join(tmp, "client_menu.pdf")
        pdf.client_menu_pdf(db, sheet, cm_path)
        text = pdf_text(cm_path)

        # Header, renamed menu, long description, complete macros, prices
        for expected in ("Sample Kitchen", "555-0100", "Sample City",
                         "Catering Menu", "Macros per serving", "Rob's Menu", "Menu 2",
                         "Sample Classic Meatloaf", "Sample pan gravy.",
                         "500 kcal", "52.0 g", "30.0 g", "150 mg",
                         "Sample Green Beans", "Price per person", "$19.50", "$24.00",
                         "Macros are per serving. Prices are per person."):
            self.assertIn(expected, text, expected)

        # Locked client printout rule: NO asterisks, NO partial numbers for incomplete Green Beans
        # Green Beans partial butter would be 72 kcal / 8.1 g fat — must NOT appear!
        self.assertNotIn("*", text)
        self.assertNotIn("Incomplete", text)
        self.assertNotIn("72 kcal", text)
        self.assertNotIn("8.1 g", text)
        self.assertNotIn("(sample)", text.lower())
        self.assertNotIn("Cooked up by", text)

        # Quote PDF stays the contract with no macros
        tid, _ = make_saved_template(db, "Sample Menu 1", r["meatloaf"])
        ev = db.get_event(tid)["data"]
        ev["customer"] = "Sample Client"
        q_path = os.path.join(tmp, "quote.pdf")
        pdf.quote_pdf(db, ev, q_path)
        q_text = pdf_text(q_path)
        self.assertIn("Catering Quote", q_text)
        self.assertNotIn("kcal", q_text)
        self.assertNotIn("Macros", q_text)

    def test_multipage_client_menu_pdf(self):
        db = mem()
        r = seed_sample_recipes(db)
        dishes = [
            {"recipe_id": r["meatloaf"],
             "text": f"Sample Dish {i} - A longer descriptive line for page break testing."}
            for i in range(45)
        ]
        sheet = {"name": "Big Menu", "data": {"menus": [
            {"name": "Menu 1", "price": 25.0, "price_source": "typed",
             "template_id": None, "template_name": "", "dishes": dishes}
        ]}}
        path = os.path.join(tempfile.mkdtemp(), "big.pdf")
        pdf.client_menu_pdf(db, sheet, path)
        text = pdf_text(path)
        self.assertIn("Sample Dish 0", text)
        self.assertIn("Sample Dish 44", text)
        self.assertGreaterEqual(text.count(""), 2)

    def test_version_changelog_and_no_real_name(self):
        self.assertEqual(__version__, "0.3.27-beta")
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as fh:
            log = fh.read()
        self.assertIn("## 0.3.27-beta (not released)", log)
        self.assertLess(log.index("## 0.3.27-beta"), log.index("## 0.3.26-beta"))
        forbidden = ("Der" + "rek").lower()
        for rel in ("brigadeos/catering.py", "brigadeos/ui_catering.py",
                    "brigadeos/pdf.py", "brigadeos/ui_help.py",
                    "README.md", "CHANGELOG.md"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                self.assertNotIn(forbidden, fh.read().lower(), rel)


@gui_class
class ClientMenuScreenTests(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui_catering
        self.app, self.db = make_app()
        self.db.set_currency("$")
        self.db.set_setting("restaurant_name", "Sample Kitchen")
        ui_catering.ASK_ANSWERS.clear()

    def tearDown(self):
        self.app.destroy()

    def open_client_menu(self):
        from brigadeos.ui_catering import CateringScreen
        self.app.show(CateringScreen)
        self.app.update()
        scr = self.app.current
        scr.nb.select(scr.client_menu_tab)
        self.app.update()
        self.app.update()
        return scr

    def test_tab_fits_and_full_editor_workflow(self):
        from brigadeos import ui_catering
        from brigadeos.ui_catering import ClientMenuDishDialog
        r = seed_sample_recipes(self.db)
        tid, tpl_pp = make_saved_template(self.db, "Sample Menu 1", r["meatloaf"])

        # Put the recipe on the Cost Card too so we can prove editing Client Menu wording
        # does NOT touch the Cost Card or the Recipe Manager recipe.
        scr = self.open_client_menu()
        scr.ev["lines"].append(
            catering.new_line("recipe", ref_id=r["meatloaf"], name="Sample Classic Meatloaf"))
        scr.save_now()
        scr.cm_refresh_templates()

        # Every control on Client Menu fits inside 1024x768
        for w in _walk(scr.client_menu_tab):
            if w.winfo_class() in ("TButton", "TEntry", "TCombobox", "TRadiobutton") and w.winfo_ismapped():
                self.assertTrue(fully_visible(self.app, w), (w.winfo_class(), str(w)))

        # Create sheet, add two menus, rename Menu 1 -> Rob's Menu
        scr.new_client_menu("Sample Catering Menu")
        scr.cm_add_menu("Menu 1")
        scr.cm_add_menu("Menu 2")
        scr.select_cm_row(("menu", 0))
        scr.cm_rename_menu(0, "Rob's Menu")
        self.assertEqual(scr.cm_data()["menus"][0]["name"], "Rob's Menu")

        # Add complete dish with long description to Rob's Menu
        long_desc = (
            "Sample Classic Meatloaf - Sample grass-fed beef minced and seasoned with "
            "onions, garlic and herbs, served with Sample pan gravy."
        )
        d = scr.cm_add_dish()
        self.assertIsInstance(d, ClientMenuDishDialog)
        d.recipe_var.set("Sample Classic Meatloaf")
        d._recipe_changed()
        d.set_text(long_desc)
        d.save()

        # Add incomplete dish to Rob's Menu
        d2 = scr.cm_add_dish()
        d2.recipe_var.set("Sample Green Beans")
        d2._recipe_changed()
        d2.set_text("Sample Green Beans - Buttered green beans with toasted almonds.")
        d2.save()
        self.app.update()

        # Verify recipe name and Cost Card line are completely untouched
        self.assertEqual(self.db.get_recipe(r["meatloaf"])["name"], "Sample Classic Meatloaf")
        self.assertEqual(scr.ev["lines"][0]["name"], "Sample Classic Meatloaf")

        # Verify wrapped description labels exist and incomplete dish is flagged with '*' in editor
        self.assertGreaterEqual(len(scr._cm_desc_labels), 2)
        self.assertGreater(int(scr._cm_desc_labels[0].cget("wraplength")), 100)
        inc_labels = scr._cm_row_widgets[("dish", 0, 1)][1]
        self.assertIn("*", inc_labels[2].cget("text"))  # Calories cell flagged with *

        # Price from saved template on Rob's Menu
        scr.select_cm_row(("menu", 0))
        scr.cm_tpl_cb.current(0)
        scr.cm_use_template_price()
        m0 = scr.cm_data()["menus"][0]
        self.assertEqual(m0["price_source"], "template")
        self.assertEqual(m0["price"], tpl_pp)
        self.assertEqual(m0["template_name"], "Sample Menu 1")

        # Typed price on Menu 2
        scr.select_cm_row(("menu", 1))
        scr.cm_price_mode.set("typed")
        scr.cm_price_var.set("28.00")
        scr.cm_save_typed_price()
        m1 = scr.cm_data()["menus"][1]
        self.assertEqual(m1["price_source"], "typed")
        self.assertEqual(m1["price"], 28.0)

        # Move dish up/down works
        scr.select_cm_row(("dish", 0, 1))
        scr.cm_move_selected(-1)
        self.assertEqual(scr.cm_data()["menus"][0]["dishes"][0]["recipe_id"], r["green_beans"])
        scr.cm_move_selected(1)
        self.assertEqual(scr.cm_data()["menus"][0]["dishes"][0]["recipe_id"], r["meatloaf"])

        # Print / PDF writes valid PDF with blank macros for incomplete dish
        out_pdf = os.path.join(tempfile.mkdtemp(), "takeaway.pdf")
        res = scr.print_client_menu(path=out_pdf)
        self.assertEqual(res, out_pdf)
        text = pdf_text(out_pdf)
        self.assertIn("Rob's Menu", text)
        self.assertIn("500 kcal", text)
        self.assertNotIn("*", text)
        self.assertNotIn("72 kcal", text)

        # Rename & delete sheet
        scr.rename_client_menu("Renamed Sheet")
        self.assertEqual(self.db.get_client_menu(scr.cm_sheet_id)["name"], "Renamed Sheet")
        scr.delete_client_menu()
        self.assertEqual(self.db.list_client_menus(), [])


if __name__ == "__main__":
    unittest.main()
