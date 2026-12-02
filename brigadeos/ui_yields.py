# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: Inventory > Yields. A reference list of trim yields (AP to EP, never over 100%) and
cooked yields (dry to cooked weight, can be over 100%). Every number can be changed, and you
can add your own items in any category. Print or Save PDF like a recipe."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import pdf, rules, units
from .labels import title_case
from .ui_common import StripedTreeview  # noqa: F401
from .ui_common import (BG, CHARCOAL, STEEL, confirm, focus_list, modal, row_menu,
                        set_heading)
from .ui_count import _PrintMixin

COLS = [("item", "Item", 330, "w"), ("trim", "Trim Yield %", 100, "e"),
        ("cooked", "Cooked Yield %", 120, "e"), ("source", "Source", 185, "w"),
        ("notes", "Notes", 320, "w")]


class YieldsScreen(_PrintMixin, tk.Frame):
    title_text = "Yields"
    file_stem = "Yields"

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        from .ui import InventoryScreen
        ttk.Button(top, text="‹ Inventory",
                   command=lambda: app.show(InventoryScreen)).pack(side="left")
        tk.Label(top, text="Yields", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        self.print_bar(top)
        tk.Label(self, text=pdf.YIELDS_NOTE + " Double-click a row to change it. "
                 "Source is yours to edit: pick one or type your own (for example My trim test).",
                 bg=BG, fg=STEEL, font=(f, 10), wraplength=1050, justify="left"
                 ).pack(anchor="w", pady=(8, 0))
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=(10, 6))
        self.trees = {}
        for cat in rules.YIELD_CATEGORIES:
            page = tk.Frame(self.nb, bg=BG)
            self.nb.add(page, text=cat)
            tree = StripedTreeview(page, columns=[c[0] for c in COLS], show="headings",
                                selectmode="browse")
            for k, t, w, a in COLS:
                set_heading(tree, k, t, w, a, stretch=(k in ("item", "notes")))
            sb = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            tree.bind("<Double-1>", lambda e: self.edit())
            tree.bind("<Return>", lambda e: e.widget.selection() and self.edit())
            row_menu(tree, lambda iid: ([("Edit", self.edit), ("Delete", self.delete), None,
                                         ("Add Item", self.add)] if iid else
                                        [("Add Item", self.add)]))
            self.trees[cat] = tree
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text="Add Item", command=self.add).pack(side="left")
        ttk.Button(bar, text="Edit", command=self.edit).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete", command=self.delete).pack(side="left")
        self.cite = tk.Label(self, text=pdf.USDA_AH102, bg=BG, fg=STEEL, font=(f, 9, "italic"),
                             wraplength=1050, justify="left", anchor="w")
        self.cite.pack(fill="x", pady=(8, 0))
        self.status = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), anchor="w")
        self.status.pack(fill="x")
        self.refresh()

    def current_category(self):
        return rules.YIELD_CATEGORIES[self.nb.index(self.nb.select())]

    def refresh(self):
        for cat, tree in self.trees.items():
            sel = tree.selection()
            tree.delete(*tree.get_children())
            for r in self.app.db.list_yields(cat):
                tree.insert("", "end", iid=str(r["id"]), values=(
                    r["item"], units.fmt(r["trim_pct"]), units.fmt(r["cooked_pct"]),
                    r["source"] or "", r["notes"] or ""))
            if sel and tree.exists(sel[0]):
                tree.selection_set(sel[0])
                tree.see(sel[0])
        focus_list(self.trees[self.current_category()])

    def selected_id(self):
        sel = self.trees[self.current_category()].selection()
        return int(sel[0]) if sel else None

    def add(self):
        YieldDialog(self, None, self.current_category())

    def edit(self):
        yid = self.selected_id()
        if yid is None:
            messagebox.showinfo("Edit", "Click a row first.", parent=self)
            return
        YieldDialog(self, self.app.db.get_yield(yid), self.current_category())

    def delete(self):
        yid = self.selected_id()
        if yid is None:
            messagebox.showinfo("Delete", "Click a row first.", parent=self)
            return
        row = self.app.db.get_yield(yid)
        if confirm(self, "Delete yield", f"Delete '{row['item']}' from the Yields list?\n"
                   "This cannot be undone."):
            self.app.db.delete_yield(yid)
            self.refresh()

    def write_pdf(self, path):
        pdf.yields_pdf(self.app.db, path)


class YieldDialog(tk.Toplevel):
    """Add or change one Yields row. Trim Yield % is 0-100; Cooked Yield % can be over 100."""
    def __init__(self, screen, row, category):
        super().__init__(screen.app)
        self.screen, self.row_data = screen, row
        app = screen.app
        self.title("Edit Yield" if row else "Add Yield")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = app.family

        def val(k, d=""):
            if not row or row.get(k) is None:
                return d
            return units.fmt_input(row[k]) if isinstance(row[k], float) else row[k]
        self.v = {"category": tk.StringVar(value=row["category"] if row else category),
                  "item": tk.StringVar(value=val("item")),
                  "trim_pct": tk.StringVar(value=val("trim_pct")),
                  "cooked_pct": tk.StringVar(value=val("cooked_pct")),
                  "source": tk.StringVar(value=val("source", "" if row else "My kitchen")),
                  "notes": tk.StringVar(value=val("notes"))}
        rows = [("Category", ttk.Combobox(self, textvariable=self.v["category"],
                                          values=rules.YIELD_CATEGORIES, width=22,
                                          state="readonly"), None),
                ("Item", ttk.Entry(self, textvariable=self.v["item"], width=40), None),
                ("Trim yield %", ttk.Entry(self, textvariable=self.v["trim_pct"], width=10),
                 "AP to EP, 0-100. Type 80 for 80%."),
                ("Cooked yield %", ttk.Entry(self, textvariable=self.v["cooked_pct"], width=10),
                 "dry to cooked weight. 300 = 1 kg dry makes 3 kg."),
                ("Source", ttk.Combobox(self, textvariable=self.v["source"],
                                       values=rules.YIELD_SOURCES, width=38),
                 "pick one, or type your own"),
                ("Notes", ttk.Entry(self, textvariable=self.v["notes"], width=40), None)]
        for i, (label, w, hint) in enumerate(rows):
            tk.Label(self, text=title_case(label), bg=BG, fg=CHARCOAL, font=(f, 11)).grid(
                row=i, column=0, sticky="w", pady=3, padx=(0, 14))
            w.grid(row=i, column=1, sticky="w", pady=3)
            if hint:
                tk.Label(self, text=hint, bg=BG, fg=STEEL, font=(f, 9)).grid(
                    row=i, column=2, sticky="w", padx=(8, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=len(rows), column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=8)
        modal(self, app)

    def save(self):
        data = {k: v.get() for k, v in self.v.items()}
        db = self.screen.app.db
        try:
            if self.row_data:
                db.update_yield(self.row_data["id"], data)
                yid = self.row_data["id"]
            else:
                yid = db.add_yield(data)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.destroy()
        cat = data["category"]
        self.screen.nb.select(rules.YIELD_CATEGORIES.index(cat))
        self.screen.refresh()
        tree = self.screen.trees[cat]
        if tree.exists(str(yid)):
            tree.selection_set(str(yid))
            tree.see(str(yid))
