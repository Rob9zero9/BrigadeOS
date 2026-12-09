"""0.3.17.1: Inventory Add Item / Edit Item, Bought As row keyboard.

1. Purchased Pack unit box (type-or-pick): a typed letter jumps to the unit even when the
   list is closed, like the other unit drop-downs. A typed-in pack size that is not on the
   list ('750 mL bottle') is still typed letter by letter.
2. Left / Right move box to box along the Bought As row, like the fields above it, instead
   of walking the text cursor through '1' or 'cs'.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from brigadeos import ui_common  # noqa: E402
from test_031 import make_app  # noqa: E402
from test_032 import gui  # noqa: E402


def legacy_item(db):
    return db.get_item(db.add_item(dict(
        area="Bar", description="Red wine", unit="cs", on_hand=5, pack_count=12,
        pack_size="750 mL bottle", purchase_weight=9000, weight_unit="mL", price=10)))


def saved_item(db):
    return db.get_item(db.add_item(dict(
        area="Dry", description="Flour", unit="kg", on_hand=5, par=2, vendor="Sysco",
        pack_count=1, pack_size="cs", case_count=1, price=10)))


def dialogs_for(app, db):
    from brigadeos.ui import ItemDialog
    out = []
    for label, item in (("Add", None), ("Edit", saved_item(db))):
        dlg = ItemDialog(app, "Dry", item, lambda: None)
        app.update()
        out.append((label, dlg))
    return out


def press(app, w, key):
    w.focus_force()
    app.update()
    w.event_generate(f"<KeyPress-{key}>")
    app.update()


BOUGHT = ("pack_count_entry", "pack_cb", "case_count_entry", "case_cb", "each_entry",
          "each_cb", "price_entry")


# ======================================================================
@gui
class PurchasedPackClosedJump(unittest.TestCase):
    def test_closed_box_typed_letter_jumps_in_add_and_edit(self):
        app, db = make_app()
        try:
            for label, dlg in dialogs_for(app, db):
                cb = dlg.pack_cb
                self.assertEqual(str(cb.cget("state")), "normal", label)   # still type-or-pick
                self.assertFalse(ui_common._list_is_open(cb), label)
                cb.set("ea")
                cb._jump_at = 0
                press(app, cb, "c")
                self.assertEqual(cb.get(), "cs", label)
                self.assertFalse(ui_common._list_is_open(cb), label)
                press(app, cb, "n")          # within 1 s: "cn"
                self.assertEqual(cb.get(), "cn", label)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_closed_box_matches_the_readonly_unit_box_above_it(self):
        app, db = make_app()
        try:
            from brigadeos.ui import ItemDialog
            dlg = ItemDialog(app, "Dry", None, lambda: None)
            app.update()
            unit = dlg.vendor_cb.tk_focusNext().tk_focusNext()
            self.assertEqual(str(unit.cget("state")), "readonly")
            for seq in (("b", "g"), ("f", "l"), ("k",)):
                results = []
                for cb in (unit, dlg.pack_cb):
                    cb.set("")
                    cb._jump_at = 0
                    got = []
                    for k in seq:
                        press(app, cb, k)
                        got.append(cb.get())
                    results.append(got)
                values = [str(v) for v in dlg.pack_cb.cget("values")]
                # Each letter picks the first unit on that box's list that starts with it
                # (the two lists are ordered differently: Purchased Pack lists cs first).
                for got in results[1]:
                    self.assertIn(got, values, seq)
                self.assertTrue(results[1][0].lower().startswith(seq[0]), seq)
                self.assertEqual(results[1][-1].lower().startswith("".join(seq)), True, seq)
        finally:
            app.destroy()

    def test_digit_is_still_typed_so_a_custom_pack_size_can_start(self):
        app, db = make_app()
        try:
            for label, dlg in dialogs_for(app, db):
                cb = dlg.pack_cb
                cb.set("")
                cb._jump_at = 0
                cb.icursor("end")
                for k in ("7", "5", "0"):
                    press(app, cb, k)
                self.assertEqual(cb.get(), "750", label)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_typed_in_pack_size_not_on_the_list_is_still_edited(self):
        app, db = make_app()
        try:
            from brigadeos.ui import ItemDialog
            dlg = ItemDialog(app, "Bar", None, lambda: None)
            app.update()
            cb = dlg.pack_cb
            cb.set("750 mL bottle")
            cb.icursor("end")
            cb._jump_at = 0
            press(app, cb, "s")
            self.assertEqual(cb.get(), "750 mL bottles")
        finally:
            app.destroy()

    def test_open_list_still_jumps(self):
        app, db = make_app()
        try:
            for label, dlg in dialogs_for(app, db):
                cb = dlg.pack_cb
                cb.set("ea")
                cb._jump_at = 0
                cb.focus_force()
                app.update()
                ui_common._post_combo(cb)
                app.update()
                self.assertTrue(ui_common._list_is_open(cb), label)
                cb.event_generate("<KeyPress-b>")
                app.update()
                self.assertEqual(cb.get(), "btl", label)
                cb.tk.call("ttk::combobox::Unpost", str(cb))
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_legacy_custom_pack_size_is_kept_on_save(self):
        from unittest import mock
        from brigadeos.ui import ItemDialog
        app, db = make_app()
        try:
            it = legacy_item(db)
            dlg = ItemDialog(app, "Bar", it, lambda: None)
            app.update()
            with mock.patch("tkinter.messagebox.showerror") as err:
                dlg.save()
                app.update()
            err.assert_not_called()
            self.assertEqual(db.get_item(it["id"])["pack_size"], "750 mL bottle")
        finally:
            app.destroy()


# ======================================================================
@gui
class BoughtAsRowArrows(unittest.TestCase):
    def names(self, dlg):
        names = {str(getattr(dlg, n)): n for n in BOUGHT + ("vendor_cb",)}
        on_hand = dlg.vendor_cb.tk_focusNext()
        names[str(on_hand)] = "on_hand"
        names[str(on_hand.tk_focusNext())] = "on_hand_unit"
        names[str(on_hand.tk_focusNext().tk_focusNext())] = "par"
        return names

    def walk(self, app, start, key, n):
        names = self.names(self.dlg)
        start.focus_force()
        app.update()
        seq = []
        for _ in range(n):
            f = ui_common.safe_focus_get(app)
            seq.append(names.get(str(f), "other"))
            f.event_generate(f"<{key}>")
            app.update()
        return seq

    def test_right_moves_box_to_box_along_bought_as_add_and_edit(self):
        app, db = make_app()
        try:
            for label, dlg in dialogs_for(app, db):
                self.dlg = dlg
                names = self.names(dlg)
                par = [w for w in names if names[w] == "par"][0]
                p = dlg.nametowidget(par)
                p.selection_clear()
                p.icursor("end")             # Par itself keeps the 0.3.7 cursor rule
                seq = self.walk(app, p, "Right", 8)
                self.assertEqual(seq, ["par", "pack_count_entry", "pack_cb", "case_count_entry",
                                       "case_cb", "each_entry", "each_cb", "price_entry"], label)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_left_moves_back_box_to_box_along_bought_as(self):
        app, db = make_app()
        try:
            for label, dlg in dialogs_for(app, db):
                self.dlg = dlg
                seq = self.walk(app, dlg.price_entry, "Left", 8)
                self.assertEqual(seq, ["price_entry", "each_cb", "each_entry", "case_cb",
                                       "case_count_entry", "pack_cb", "pack_count_entry",
                                       "par"], label)
                dlg.destroy()
                app.update()
        finally:
            app.destroy()

    def test_other_fields_keep_cursor_movement_inside_the_text(self):
        """Fields outside Bought As keep 0.3.7: Left / Right move the cursor in the text."""
        app, db = make_app()
        try:
            from brigadeos.ui import ItemDialog
            dlg = ItemDialog(app, "Dry", saved_item(db), lambda: None)
            app.update()
            on_hand = dlg.vendor_cb.tk_focusNext()
            self.assertEqual(on_hand.get(), "5")
            on_hand.focus_force()
            app.update()
            on_hand.selection_clear()
            on_hand.icursor(0)
            on_hand.event_generate("<Right>")
            app.update()
            self.assertIs(ui_common.safe_focus_get(app), on_hand)
            self.assertEqual(on_hand.index("insert"), 1)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
