# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Next update: on the Inventory Chemical tab, the SDS column says "None Yet" when a
chemical has no SDS saved, instead of staying blank. "Link" stays when a link is saved,
the column is a little wider (80 px), and a chemical can still be saved without an SDS."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_031 import dialogs, make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def sds_cells(tree):
    col = list(tree["columns"]).index("sds")
    return {tree.item(iid, "values")[1]: tree.item(iid, "values")[col]
            for iid in tree.get_children()}


@gui
class SDSNoneYet(unittest.TestCase):
    def test_sds_column_is_80_px_wide(self):
        from brigadeos.ui import COLUMNS, InventoryScreen
        self.assertEqual([c[2] for c in COLUMNS if c[0] == "sds"], [80])
        app, db = make_app()
        try:
            app.show(InventoryScreen)
            app.update()
            tree = app.current.trees["Chemical"]
            self.assertEqual(int(tree.column("sds", "width")), 80)
        finally:
            app.destroy()

    def test_chemical_without_sds_says_none_yet_and_link_stays(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            db.add_item(dict(area="Chemical", description="Degreaser", unit="gal"))
            db.add_item(dict(area="Chemical", description="Glass Cleaner", unit="gal",
                             sds=""))
            db.add_item(dict(area="Chemical", description="Quat Sanitizer", unit="gal",
                             sds="https://example.com/sds/quat"))
            db.add_item(dict(area="Chemical", description="Floor Cleaner", unit="gal",
                             sds="www.example.com/sds/floor"))
            app.show(InventoryScreen)
            app.update()
            got = sds_cells(app.current.trees["Chemical"])
            self.assertEqual(got["Degreaser"], "None Yet")
            self.assertEqual(got["Glass Cleaner"], "None Yet")
            self.assertEqual(got["Quat Sanitizer"], "Link")
            self.assertEqual(got["Floor Cleaner"], "Link")
            self.assertNotIn("None Yet*", got.values())
        finally:
            app.destroy()

    def test_older_attached_sds_file_is_not_called_none_yet(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            db.add_item(dict(area="Chemical", description="Quat", unit="ea",
                             sds="sds/quat.pdf"))
            app.show(InventoryScreen)
            app.update()
            self.assertEqual(sds_cells(app.current.trees["Chemical"])["Quat"], "")
        finally:
            app.destroy()

    def test_non_chemical_items_stay_blank(self):
        from brigadeos.ui import InventoryScreen
        app, db = make_app()
        try:
            db.add_item(dict(area="Dry", description="Flour", unit="kg"))
            db.add_item(dict(area="Cold", description="Milk", unit="gal"))
            db.add_item(dict(area="Bar", description="Lager", unit="keg"))
            app.show(InventoryScreen)
            app.update()
            for area in ("Dry", "Cold", "Bar", "Freezer"):
                tree = app.current.trees[area]
                self.assertNotIn("sds", tree["displaycolumns"])
                self.assertNotIn("None Yet", sds_cells(tree).values(), area)
        finally:
            app.destroy()

    def test_saving_a_chemical_without_an_sds_still_works(self):
        from brigadeos.ui import InventoryScreen, ItemDialog
        app, db = make_app()
        try:
            app.show(InventoryScreen)
            app.update()
            ItemDialog(app, "Chemical", None, app.current.refresh)
            app.update()
            dlg = dialogs(app)[-1]
            dlg.v["description"].set("Degreaser")
            dlg.v["sds"].set("")
            dlg.save()
            app.update()
            items = db.list_items("Chemical")
            self.assertEqual([it["description"] for it in items], ["Degreaser"])
            self.assertFalse(items[0].get("sds"))
            self.assertEqual(sds_cells(app.current.trees["Chemical"])["Degreaser"],
                             "None Yet")
        finally:
            app.destroy()

    def test_printed_sds_list_wording_is_unchanged(self):
        import tempfile
        from brigadeos import pdf
        app, db = make_app()
        try:
            db.add_item(dict(area="Chemical", description="Degreaser", unit="gal"))
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "SDS List.pdf")
                pdf.sds_list_pdf(db, path)
                data = open(path, "rb").read()
            self.assertIn(b"None yet: ask the vendor", data)
            self.assertNotIn(b"None Yet", data)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
