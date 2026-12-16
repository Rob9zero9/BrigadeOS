"""0.3.19: Conversion Quick Reference additions.

1. The row line under each table (the whole picked row) is bold; the gray hint is not.
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def pump(app, n=10):
    for _ in range(n):
        app.update()
        time.sleep(0.01)


def open_reference(size="1024x768+0+0"):
    from brigadeos.ui import InventoryScreen
    app, db = make_app(size)
    app.show(InventoryScreen)
    pump(app)
    app.current.open_conversions()
    pump(app, 20)
    return app, db, app.current


def is_bold(widget):
    return "bold" in widget.tk.splitlist(widget.cget("font"))


@gui
class BoldRowLine(unittest.TestCase):
    def test_picked_row_line_is_bold_and_hint_is_not(self):
        app, db, cs = open_reference()
        try:
            tree = cs.trees["Basics"]
            detail = cs.tables[str(tree)]["detail"]
            self.assertFalse(is_bold(detail))
            iid = tree.get_children()[0]
            tree.selection_set(iid)
            pump(app, 4)
            self.assertTrue(is_bold(detail))
            self.assertIn("Item:", detail.cget("text"))
            tree.selection_set(())
            pump(app, 4)
            self.assertEqual(detail.cget("text"), cs.DETAIL_HINT)
            self.assertFalse(is_bold(detail))
        finally:
            app.destroy()

    def test_pans_tab_row_line_is_bold_too(self):
        app, db, cs = open_reference()
        try:
            tree = cs.pan_trees["Hotel Pans"]
            detail = cs.tables[str(tree)]["detail"]
            tree.selection_set(tree.get_children()[0])
            pump(app, 4)
            self.assertTrue(is_bold(detail))
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
