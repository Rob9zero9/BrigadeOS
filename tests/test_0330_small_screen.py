"""0.3.30: full Conversion tab names and every Cost Card column fit a 1024-wide window."""
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from test_031 import fully_visible, make_app
from test_033 import ciabatta
from test_0314 import gui_class


@gui_class
class SmallScreenLayout(unittest.TestCase):
    def setUp(self):
        from brigadeos import ui
        original = ui.pick_font

        def font(root):
            import tkinter.font as tkfont
            families = set(tkfont.families(root))
            root.tk.call("tk", "scaling", 96 / 72)
            return "DejaVu Sans" if "DejaVu Sans" in families else original(root)

        patcher = mock.patch.object(ui, "pick_font", side_effect=font)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.app, self.db = make_app("1024x768+0+0")
        self.addCleanup(self.app.destroy)

    def resize(self, size):
        self.app.geometry(size + "+0+0")
        for _ in range(8):
            self.app.update()
            time.sleep(0.02)

    def test_conversion_tab_names_are_fully_visible(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos import ui_conversions

        self.app.show(ui_conversions.ConversionScreen)
        self.resize("1024x768")
        nb = self.app.current.nb
        expected = ["Basics", "Baking & Dry Goods", "Herbs & Spices", "Fats & Oils",
                    "Dairy & Eggs", "Starches & Grains", "Pans & Scoops", "Meat Cuts"]
        for size in ("1024x768", "1366x768", "1024x768"):
            self.resize(size)
            for selected in (0, 5, 7):
                nb.select(selected)
                self.app.update()
                with self.subTest(size=size, selected=expected[selected]):
                    labels = [nb.tab(t, "text") for t in nb.tabs()]
                    self.assertEqual(labels, expected)
                    style = ttk.Style(nb)
                    name = nb.cget("style") or "TNotebook"
                    font = tkfont.Font(root=nb, font=style.lookup(name + ".Tab", "font"))
                    padding = style.lookup(name + ".Tab", "padding")
                    padding = [nb.winfo_pixels(p) for p in
                               (padding if isinstance(padding, (tuple, list))
                                else nb.tk.splitlist(str(padding)))]
                    left_pad = padding[0]
                    right_pad = padding[2] if len(padding) >= 3 else padding[0]
                    if size == "1366x768":
                        self.assertEqual(name, "TNotebook")
                        self.assertEqual((left_pad, right_pad), (16, 16))

                    # Measure the tabs Tk actually draws.
                    y = 12
                    ranges = {}
                    for x in range(nb.winfo_width()):
                        try:
                            i = nb.index("@%d,%d" % (x, y))
                        except Exception:
                            continue
                        if i in ranges:
                            ranges[i][1] = x
                        else:
                            ranges[i] = [x, x]
                    self.assertEqual(sorted(ranges), list(range(len(expected))))
                    for i, label in enumerate(labels):
                        first, last = ranges[i]
                        width = last - first + 1
                        # The clam theme gives the selected tab its own padding.
                        effective = style.lookup(name + ".Tab", "padding",
                                                 ["selected"] if i == selected else [])
                        effective = [nb.winfo_pixels(p) for p in
                                     (effective if isinstance(effective, (tuple, list))
                                      else nb.tk.splitlist(str(effective)))]
                        side = effective[0] + (effective[2] if len(effective) >= 3 else effective[0])
                        self.assertGreaterEqual(
                            width + 1, font.measure(label) + side,
                            "%s is cut short at %s" % (label, size))
                        self.assertLess(last, nb.winfo_width())

    def test_cost_card_shows_every_column(self):
        import tkinter.font as tkfont
        from tkinter import ttk
        from brigadeos.ui_recipes import DishScreen

        rid, main = ciabatta(self.db)
        self.app.show(DishScreen, rid, "cost")
        self.resize("1024x768")
        scr = self.app.current
        tree = scr.lines
        expected = ["Ingredient", "Amount", "Yield %", "Unit Cost", "Total Cost", "Main Item"]
        style = ttk.Style(tree)
        head = tkfont.Font(root=tree, font=style.lookup("Treeview.Heading", "font"))
        cell = tkfont.Font(root=tree, font=style.lookup("Treeview", "font"))

        for size in ("1024x768", "1366x768", "1024x768"):
            self.resize(size)
            with self.subTest(size=size):
                cols = list(tree["columns"])
                self.assertEqual([tree.heading(c, "text") for c in cols], expected)
                first, last = tree.xview()
                self.assertEqual((round(first, 3), round(last, 3)), (0.0, 1.0))
                self.assertLessEqual(sum(int(tree.column(c, "width")) for c in cols),
                                     tree.winfo_width())
                for c in cols:
                    box = tree.bbox(str(main), c)
                    self.assertTrue(box, c)
                    x, _, w, _ = box
                    self.assertGreaterEqual(x, 0, c)
                    self.assertLessEqual(x + w, tree.winfo_width(), c)
                    width = int(tree.column(c, "width"))
                    self.assertGreaterEqual(width, head.measure(tree.heading(c, "text")), c)
                    if c != "name":
                        for row in tree.get_children():
                            value = str(tree.set(row, c))
                            self.assertGreaterEqual(width, cell.measure(value), (c, value))
                self.assertTrue(fully_visible(self.app, tree))

        # Refreshing after a typed yield keeps all columns in view.
        scr.yield_var.set("1000")
        scr.save_yield()
        self.app.update()
        self.assertEqual(tree.xview(), (0.0, 1.0))
        self.assertLessEqual(sum(int(tree.column(c, "width")) for c in tree["columns"]),
                             tree.winfo_width())


if __name__ == "__main__":
    unittest.main()
