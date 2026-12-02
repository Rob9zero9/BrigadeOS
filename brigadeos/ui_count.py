# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Inventory Count and Order Sheet screens (step 3)."""
import os
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import orders, pdf, rules, units
from .labels import title_case  # noqa: F401
from .ui_common import StripedTreeview  # noqa: F401
from .ui_common import set_heading  # noqa: F401
from .ui_common import (ALLERGEN_FG, BG, CHARCOAL, LOW_BG, LOW_FG, STEEL, focus_list,
                        step_tree)
from .ui_common import row_menu
from .ui_recipes import open_file


class _PrintMixin:
    """Print and Save PDF, shared by both screens. Page size comes from Settings."""
    title_text = ""
    file_stem = ""

    def print_bar(self, top):
        ttk.Button(top, text="Save PDF…", command=self.save_pdf,
                   style="Small.TButton").pack(side="right")
        ttk.Button(top, text="Print", command=self.print_view,
                   style="Small.TButton").pack(side="right", padx=6)

    def write_pdf(self, path):
        raise NotImplementedError

    def save_pdf(self):
        downloads = Path.home() / "Downloads"
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialdir=str(downloads if downloads.is_dir() else Path.home()),
            initialfile=self.file_stem + ".pdf")
        if path:
            try:
                self.write_pdf(path)
            except OSError as e:
                messagebox.showerror("Save PDF", "Could not save the PDF there "
                                     f"({e.strerror or 'the file cannot be written'}). "
                                     "Pick another folder.", parent=self)
                return
            self.status.config(text=f"Saved {path}", fg=STEEL)

    def print_view(self):
        path = os.path.join(tempfile.gettempdir(), self.file_stem + ".pdf")
        try:
            self.write_pdf(path)
            open_file(path)  # opens in the PDF viewer, where you press Print
        except OSError as e:
            messagebox.showerror("Print", "Could not open the page to print "
                                 f"({e.strerror or 'no PDF viewer found'}). Use Save PDF… "
                                 "and open the file yourself.", parent=self)


def _home(app):
    from .ui import HomeScreen
    app.show(HomeScreen)


class CountScreen(_PrintMixin, tk.Frame):
    """Walk the shelves one storage area at a time and type what is there."""
    file_stem = "Inventory Count"

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: _home(app)).pack(side="left")
        tk.Label(top, text="Inventory Count", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        self.print_bar(top)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=(12, 8))
        cols = [("description", "Item", 330, "w"), ("unit", "Unit", 80, "w"),
                ("par", "Par", 90, "e"), ("on_hand", "On hand", 100, "e"),
                ("order", "To order", 190, "e"), ("status", "Status", 110, "w")]
        self.trees = {}
        for area in rules.AREAS:
            page = tk.Frame(self.nb, bg=BG)
            self.nb.add(page, text=area)
            tree = StripedTreeview(page, columns=[c[0] for c in cols], show="headings",
                                selectmode="browse")
            for k, t, w, a in cols:
                set_heading(tree, k, t, w, a, stretch=(k in ("description", "item")))
                tree.column(k, width=w, anchor=a, stretch=(k == "description"))
            tree.tag_configure("low", background=LOW_BG, foreground=LOW_FG)
            sb = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())
            row_menu(tree, lambda iid: [("Edit", self.edit), ("Delete", self.delete)]
                     if iid else [])
            self.trees[area] = tree
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.on_tab())

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        tk.Label(bar, text="On hand:", bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(side="left")
        self.count_var = tk.StringVar()
        self.entry = ttk.Entry(bar, textvariable=self.count_var, width=10, font=(f, 12))
        self.entry.pack(side="left", padx=8)
        self.unit_lbl = tk.Label(bar, text="", bg=BG, fg=CHARCOAL, font=(f, 12))
        self.unit_lbl.pack(side="left")
        ttk.Button(bar, text="Save and Next", command=self.save_next).pack(side="left", padx=12)
        self.hint = tk.Label(bar, text="Click an item, type the amount, press Enter.",
                             bg=BG, fg=STEEL, font=(f, 10))
        self.hint.pack(side="left", padx=8)
        self.entry.bind("<Return>", lambda e: self.save_next())
        # Up and Down walk the list even while the cursor sits in the On hand box
        self.entry.bind("<Up>", lambda e: (step_tree(self.current_tree(), -1), "break")[1])
        self.entry.bind("<Down>", lambda e: (step_tree(self.current_tree(), 1), "break")[1])
        self.status = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(f, 10), anchor="w")
        self.status.pack(fill="x", pady=(6, 0))
        self.refresh()

    def current_area(self):
        return rules.AREAS[self.nb.index(self.nb.select())]

    def current_tree(self):
        return self.trees[self.current_area()]

    def refresh(self, keep=None):
        for area, rows in orders.count_sheet(self.app.db):
            tree = self.trees[area]
            tree.delete(*tree.get_children())
            for r in rows:
                par = "—" if area == rules.HOUSE_MADE else units.fmt(r["par"])
                oq = r["order_text"] if r["low"] else ""
                tree.insert("", "end", iid=str(r["id"]), tags=("low",) if r["low"] else (),
                            values=(r["description"], r["unit"], par, units.fmt(r["on_hand"]),
                                    oq, "LOW" if r["low"] else ""))
        if keep and self.current_tree().exists(str(keep)):
            self.current_tree().selection_set(str(keep))
        self.on_select()

    def on_tab(self):
        kids = self.current_tree().get_children()
        if kids and not self.current_tree().selection():
            self.current_tree().selection_set(kids[0])
        self.on_select()

    def selected_id(self):
        sel = self.current_tree().selection()
        return int(sel[0]) if sel else None

    def on_select(self):
        item_id = self.selected_id()
        if item_id is None:
            self.count_var.set("")
            self.unit_lbl.config(text="")
            return
        item = self.app.db.get_item(item_id)
        self.count_var.set(units.fmt(item["on_hand"]).replace(",", ""))
        self.unit_lbl.config(text=item["unit"])
        self.entry.focus_set()
        self.entry.select_range(0, "end")

    def save_next(self):
        item_id = self.selected_id()
        if item_id is None:
            self.status.config(text="Click an item first.")
            return
        try:
            self.app.db.set_on_hand(item_id, self.count_var.get())
        except ValueError as e:
            self.status.config(text=str(e))
            return
        self.status.config(text="")
        tree = self.current_tree()
        kids = list(tree.get_children())
        nxt = kids[kids.index(str(item_id)) + 1] if kids.index(str(item_id)) + 1 < len(kids) else None
        self.refresh(keep=item_id)
        if nxt:
            tree.selection_set(nxt)
            tree.see(nxt)
        else:
            self.status.config(text=f"End of {self.current_area()}. Pick the next tab.", fg=STEEL)

    def edit(self):
        """0.3.8 right-click: open the item, as in Inventory."""
        item_id = self.selected_id()
        if item_id is not None:
            from .ui import ItemDialog
            ItemDialog(self.app, self.current_area(), self.app.db.get_item(item_id),
                       lambda: self.refresh(keep=item_id))

    def delete(self):
        item_id = self.selected_id()
        if item_id is not None:
            from .ui import delete_item
            delete_item(self, self.app, item_id, self.refresh)

    def write_pdf(self, path):
        pdf.count_sheet_pdf(self.app.db, path)


class OrderScreen(_PrintMixin, tk.Frame):
    """Simple order list: item, par, quantity to order, grouped by vendor."""
    file_stem = "Order Sheet"

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: _home(app)).pack(side="left")
        tk.Label(top, text="Order Sheet", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        self.print_bar(top)
        tk.Label(self, text="Items with a par that are below it. Quantity = par − on hand, "
                 "rounded up to a whole unit, or to whole cases when the vendor "
                 "sells by the case. Save the PDF and email it yourself; "
                 "BrigadeOS never sends email.", bg=BG, fg=STEEL, font=(f, 10),
                 wraplength=1000, justify="left").pack(anchor="w", pady=(8, 0))
        cols = [("item", "Item", 420, "w"), ("par", "Par", 140, "e"), ("qty", "Order", 220, "e")]
        frame = tk.Frame(self, bg=BG)
        frame.pack(fill="both", expand=True, pady=10)
        self.tree = StripedTreeview(frame, columns=[c[0] for c in cols], show="headings",
                                 selectmode="browse")
        for k, t, w, a in cols:
            set_heading(self.tree, k, t, w, a, stretch=(k in ("description", "item")))
            self.tree.column(k, width=w, anchor=a, stretch=(k == "item"))
        self.tree.tag_configure("vendor", background="#E1E4E8", foreground=CHARCOAL)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        row_menu(self.tree, lambda iid: [("Edit", self.edit), ("Delete", self.delete)]
                 if iid.startswith("i") else [])
        self.status = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), anchor="w")
        self.status.pack(fill="x")
        self.refresh()

    def selected_id(self):
        sel = self.tree.selection()
        return int(sel[0][1:]) if sel and sel[0].startswith("i") else None

    def edit(self):
        """0.3.8 right-click: open the item, as in Inventory."""
        item_id = self.selected_id()
        if item_id is not None:
            from .ui import ItemDialog
            item = self.app.db.get_item(item_id)
            ItemDialog(self.app, item["area"], item, self.refresh)

    def delete(self):
        item_id = self.selected_id()
        if item_id is not None:
            from .ui import delete_item
            delete_item(self, self.app, item_id, self.refresh)

    def empty_message(self):
        """Say WHY the sheet is empty: it lists only items that have a par and are below it."""
        items = [i for i in self.app.db.list_items() if not rules.is_house_made(i["area"])]
        with_par = [i for i in items if rules.has_par(i)]
        if not items:
            return ("Nothing to order yet. Add items in Inventory and give them a par.")
        if not with_par:
            return ("Nothing to order: none of your items has a par yet. Open Inventory, "
                    "edit an item and type a Par.")
        return (f"Nothing to order. {len(with_par)} of your items "
                f"{'has' if len(with_par) == 1 else 'have'} a par and none is below it. An item "
                "shows here only when what is on hand is LESS than its par. Check the amounts "
                "on Inventory Count.")

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        groups = orders.order_lines(self.app.db)
        if not groups:
            self.tree.insert("", "end", values=(self.empty_message(), "", ""))
            focus_list(self.tree)
            return
        for vendor, lines in groups:
            self.tree.insert("", "end", tags=("vendor",), values=(vendor, "", ""))
            for ln in lines:
                self.tree.insert("", "end", iid=f"i{ln['id']}", values=(
                    "    " + ln["description"], f"{units.fmt(ln['par'])} {rules.unit_label(ln['par'], ln['unit'])}",
                    ln["qty_text"]))
        focus_list(self.tree)

    def write_pdf(self, path):
        pdf.order_sheet_pdf(self.app.db, path)
