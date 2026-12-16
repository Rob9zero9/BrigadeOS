# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.21: Daily Pull Sheet screen (Inventory > Tools > Daily Pull Sheet...).

A log only: nothing on this screen changes Inventory on hand, the Order Sheet, a count or
a cost. See pulls.py for the rules."""
import datetime
import tkinter as tk
from tkinter import ttk

from . import pdf, pulls
from .ui_common import (BG, CHARCOAL, DISABLED_FG, LOW_FG, STEEL, StripedTreeview, confirm,
                        modal, row_menu, searchable_combo, set_heading,
                        unit_combo)
from .ui_count import _PrintMixin

NOTE_BG = "#EEF1F4"
COLS = [  # key, heading, width, anchor
    ("n", "#", 30, "e"),
    ("shift", "Shift", 50, "center"),
    ("station", "Station", 100, "w"),
    ("location", "Location", 90, "w"),
    ("item", "Item", 200, "w"),
    ("unit", "Unit", 62, "center"),
    ("pulled", "Qty Pulled", 78, "e"),
    ("returned", "Qty Returned", 92, "e"),
    ("net", "Net", 52, "e"),
    ("transfer", "Transfer", 66, "center"),
    ("staff", "Staff Meal", 76, "center"),
    ("initials", "Initials", 62, "center"),
]
TICK = "X"


class PullSheetScreen(_PrintMixin, tk.Frame):
    file_stem = "Daily Pull Sheet"

    def __init__(self, parent, app, day=None):
        super().__init__(parent, bg=BG, padx=20, pady=12)
        self.app = app
        self.day = day if isinstance(day, datetime.date) else (
            pulls.parse_day(day) if day else datetime.date.today())
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="\u2039 Inventory", command=self.back).pack(side="left")
        tk.Label(top, text="Daily Pull Sheet", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        self.print_bar(top)

        tk.Label(self, text="Log only: what was pulled from storage today. It does not change "
                 "Inventory on hand, and it is separate from the Order Sheet. Storeroom items "
                 "only; directs (produce, dairy, eggs, fresh fish) stay off.",
                 bg=BG, fg=STEEL, font=(f, 10), wraplength=980, justify="left").pack(
                     anchor="w", pady=(6, 0))

        row = tk.Frame(self, bg=BG)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="\u2039 Prev Day", style="Small.TButton",
                   command=lambda: self.move_day(-1)).pack(side="left")
        tk.Label(row, text="Date:", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(side="left",
                                                                           padx=(10, 4))
        self.date_var = tk.StringVar(value=self.day.isoformat())
        self.date_entry = ttk.Entry(row, textvariable=self.date_var, width=11, font=(f, 11))
        self.date_entry.pack(side="left")
        self.date_entry.bind("<Return>", lambda e: self.apply_date())
        self.date_entry.bind("<FocusOut>", lambda e: self.apply_date())
        ttk.Button(row, text="Next Day \u203a", style="Small.TButton",
                   command=lambda: self.move_day(1)).pack(side="left", padx=(6, 0))
        tk.Label(row, text="Shift:", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(side="left",
                                                                            padx=(16, 4))
        self.shift_var = tk.StringVar(value="All")
        self.shift_cb = ttk.Combobox(row, textvariable=self.shift_var,
                                     values=pulls.SHIFT_FILTERS, width=5, state="readonly",
                                     font=(f, 11))
        self.shift_cb.pack(side="left")
        self.shift_cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        tk.Label(row, text="Pulled by:", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(
            side="left", padx=(16, 4))
        self.pulled_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.pulled_var, width=12, font=(f, 11)).pack(side="left")
        tk.Label(row, text="Checked by:", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(
            side="left", padx=(12, 4))
        self.checked_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.checked_var, width=12, font=(f, 11)).pack(side="left")
        self._loading = False
        self.pulled_var.trace_add("write", lambda *a: self.save_names())
        self.checked_var.trace_add("write", lambda *a: self.save_names())

        frame = tk.Frame(self, bg=BG)
        frame.pack(fill="both", expand=True, pady=(8, 6))
        self.tree = StripedTreeview(frame, columns=[c[0] for c in COLS], show="headings",
                                    selectmode="browse")
        for key, title, width, anchor in COLS:
            set_heading(self.tree, key, title, width, anchor, stretch=(key == "item"), pad=8)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("transfer", foreground=STEEL)
        self.tree.tag_configure("prefill", foreground=DISABLED_FG)
        self.tree.bind("<Double-1>", lambda e: self.edit_line())
        self.tree.bind("<Return>", lambda e: self.edit_line())
        self.tree.bind("<Delete>", lambda e: self.delete_line())
        row_menu(self.tree, self.menu_entries)

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text="+ Add Line", command=self.add_line).pack(side="left")
        ttk.Button(bar, text="Edit Line", command=self.edit_line).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete Line", command=self.delete_line).pack(side="left")
        ttk.Button(bar, text="Pre-Filled Lines...", command=self.open_prefill).pack(
            side="left", padx=(24, 0))
        self.used_lab = tk.Label(bar, text="", bg=BG, fg=STEEL, font=(f, 10))
        self.used_lab.pack(side="right")

        tk.Label(self, text="Every line can be edited. Unit picks cs or the base unit, so a "
                 "partial case is fine. Transfer = house-made, logged but kept out of food "
                 "cost. Staff Meal = optional mark, kept for a later P&L employee meals line. "
                 "Gray rows = Transfer; light gray = a pre-filled line not typed in yet.",
                 bg=BG, fg=STEEL, font=(f, 10), wraplength=980, justify="left").pack(
                     anchor="w", pady=(6, 0))
        self.status = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), anchor="w")
        self.status.pack(fill="x")

        note = tk.Frame(self, bg=NOTE_BG, padx=10, pady=6, highlightthickness=1,
                        highlightbackground="#C9CDD2")
        note.pack(fill="x", pady=(4, 0))
        tk.Label(note, text="Planned P&L check (read only)", bg=NOTE_BG, fg=CHARCOAL,
                 font=(f, 10, "bold")).pack(anchor="w")
        self.plan_note = tk.Label(note, text=pulls.PLAN_NOTE, bg=NOTE_BG, fg=CHARCOAL,
                                  font=(f, 10), wraplength=960, justify="left")
        self.plan_note.pack(anchor="w")
        self.refresh()

    # ---- navigation -------------------------------------------------------------------
    def back(self):
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    def set_day(self, day):
        self.day = day
        self.date_var.set(day.isoformat())
        self.status.config(text="")
        self.refresh()

    def move_day(self, delta):
        self.set_day(self.day + datetime.timedelta(days=delta))

    def apply_date(self):
        text = self.date_var.get()
        if text.strip() == self.day.isoformat():
            return
        try:
            day = pulls.parse_day(text)
        except ValueError as e:
            self.status.config(text=str(e), fg=LOW_FG)
            self.date_var.set(self.day.isoformat())
            return
        self.set_day(day)

    def save_names(self):
        if not self._loading:
            self.app.db.set_pull_day(self.day, self.pulled_var.get(), self.checked_var.get())

    # ---- the table --------------------------------------------------------------------
    def refresh(self):
        db = self.app.db
        self._loading = True
        names = db.get_pull_day(self.day)
        self.pulled_var.set(names["pulled_by"])
        self.checked_var.set(names["checked_by"])
        self._loading = False
        keep = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        all_lines = db.list_pull_lines(self.day)
        shift = self.shift_var.get()
        saved = {ln["line_no"]: ln for ln in all_lines}
        pre = db.pull_prefill_items()
        last = max([pulls.SHEET_LINES] + list(saved))
        for n in range(1, last + 1):
            ln = saved.get(n)
            if ln is not None:
                if not pulls.shift_matches(ln, shift):
                    continue
                self.tree.insert("", "end", iid=f"L{n}", values=(
                    n, ln["shift"], ln["station"], ln["location"], ln["item_name"], ln["unit"],
                    pulls.fmt_qty(ln["qty_pulled"]), pulls.fmt_qty(ln["qty_returned"]),
                    pulls.fmt_qty(pulls.net(ln)), TICK if ln["is_transfer"] else "",
                    TICK if ln["is_staff_meal"] else "", ln["initials"]),
                    tags=("transfer",) if ln["is_transfer"] else ())
            elif shift in ("", "All"):
                if n <= len(pre):
                    it = pre[n - 1]
                    vals = (n, "", "", it["area"], it["description"], it["unit"]) + ("",) * 6
                    self.tree.insert("", "end", iid=f"L{n}", values=vals, tags=("prefill",))
                else:
                    self.tree.insert("", "end", iid=f"L{n}",
                                     values=(n,) + ("",) * (len(COLS) - 1))
        self.used_lab.config(text=pulls.used_text(len(all_lines)))
        keep = [k for k in keep if self.tree.exists(k)]
        if keep:
            self.tree.selection_set(keep[0])
            self.tree.focus(keep[0])

    def selected_line(self):
        sel = self.tree.selection()
        return int(sel[0][1:]) if sel else None

    def menu_entries(self, iid):
        if not iid:
            return [("+ Add Line", self.add_line)]
        n = int(iid[1:])
        has = self.app.db.get_pull_line(self.day, n) is not None
        return [("Edit Line", self.edit_line), ("Delete Line", self.delete_line, has)]

    def add_line(self):
        n = self.app.db.next_free_pull_line(self.day)
        return PullLineDialog(self, n)

    def edit_line(self):
        n = self.selected_line()
        if n is None:
            return self.add_line()
        return PullLineDialog(self, n)

    def delete_line(self):
        n = self.selected_line()
        if n is None or self.app.db.get_pull_line(self.day, n) is None:
            return False
        ln = self.app.db.get_pull_line(self.day, n)
        if not confirm(self, "Delete Line", f"Delete line {n} ({ln['item_name']}) from "
                       f"{self.day.isoformat()}?"):
            return False
        self.app.db.delete_pull_line(self.day, n)
        self.refresh()
        return True

    def open_prefill(self):
        return PrefillDialog(self)

    # ---- printing ---------------------------------------------------------------------
    def print_bar(self, top):
        ttk.Button(top, text="Save PDF\u2026", command=self.save_pdf,
                   style="Small.TButton").pack(side="right")
        ttk.Button(top, text="Print Sheet", command=self.print_view,
                   style="Small.TButton").pack(side="right", padx=6)

    def write_pdf(self, path):
        pdf.pull_sheet_pdf(self.app.db, path)


# ----------------------------------------------------------------------
class PullLineDialog(tk.Toplevel):
    """Type back one line of the sheet (line n). A pre-filled line starts with its item."""

    def __init__(self, screen, line_no):
        super().__init__(screen.app)
        self.screen, self.app, self.line_no = screen, screen.app, line_no
        db = self.app.db
        f = self.app.family
        self.title(f"Line {line_no}")
        self.configure(bg=BG, padx=22, pady=16)
        self.resizable(False, False)
        self.items = pulls.store_items(db)
        self.by_name = {i["description"]: i for i in self.items}
        ln = db.get_pull_line(screen.day, line_no)
        pre = db.pull_prefill_items()
        if ln is None:
            shift = screen.shift_var.get()
            if shift not in pulls.SHIFTS:
                prev = db.list_pull_lines(screen.day)
                shift = prev[-1]["shift"] if prev else "AM"
            ln = {"shift": shift, "station": "", "location": "", "item_id": None,
                  "item_name": "", "unit": "", "qty_pulled": None, "qty_returned": None,
                  "is_transfer": 0, "is_staff_meal": 0, "initials": ""}
            if line_no <= len(pre):
                it = pre[line_no - 1]
                ln.update(item_id=it["id"], item_name=it["description"],
                          location=it["area"], unit=it["unit"],
                          is_transfer=1 if it["area"] == "House-Made" else 0)
        tk.Label(self, text=f"{screen.day.isoformat()}, line {line_no}", bg=BG, fg=CHARCOAL,
                 font=(f, 12, "bold")).grid(row=0, column=0, columnspan=4, sticky="w")
        tk.Label(self, text="On the paper sheet, T in Station = Transfer, SM = Staff Meal.",
                 bg=BG, fg=STEEL, font=(f, 10)).grid(row=1, column=0, columnspan=4,
                                                     sticky="w", pady=(2, 10))
        self.vars = {}

        def lab(r, c, text):
            tk.Label(self, text=text, bg=BG, fg=CHARCOAL, font=(f, 11)).grid(
                row=r, column=c, sticky="w", padx=(0 if c == 0 else 14, 6), pady=3)

        def var(key, value):
            v = tk.StringVar(value="" if value is None else str(value))
            self.vars[key] = v
            return v

        lab(2, 0, "Item:")
        self.item_cb = searchable_combo(self, var("item_name", ln["item_name"]),
                                        [i["description"] for i in self.items], width=30,
                                        font=(f, 11))
        self.item_cb.grid(row=2, column=1, columnspan=3, sticky="w")
        self.item_cb.bind("<<ComboboxSelected>>", lambda e: self.on_item())
        self.item_cb.bind("<FocusOut>", lambda e: self.on_item(), add="+")
        lab(3, 0, "Shift:")
        self.shift_cb = ttk.Combobox(self, textvariable=var("shift", ln["shift"]),
                                     values=pulls.SHIFTS, width=5, state="readonly",
                                     font=(f, 11))
        self.shift_cb.grid(row=3, column=1, sticky="w")
        lab(3, 2, "Station:")
        ttk.Combobox(self, textvariable=var("station", ln["station"]),
                     values=pulls.STATIONS, width=14, font=(f, 11)).grid(
                         row=3, column=3, sticky="w")
        lab(4, 0, "Location:")
        ttk.Combobox(self, textvariable=var("location", ln["location"]),
                     values=pulls.STORE_AREAS, width=12, font=(f, 11)).grid(
                         row=4, column=1, sticky="w")
        lab(4, 2, "Unit:")
        self.unit_cb = unit_combo(self, var("unit", ln["unit"]), width=8, font=(f, 11))
        self.unit_cb.grid(row=4, column=3, sticky="w")
        lab(5, 0, "Qty Pulled:")
        ttk.Entry(self, textvariable=var("qty_pulled", pulls.fmt_qty(ln["qty_pulled"])),
                  width=8, font=(f, 11)).grid(row=5, column=1, sticky="w")
        lab(5, 2, "Qty Returned:")
        ttk.Entry(self, textvariable=var("qty_returned", pulls.fmt_qty(ln["qty_returned"])),
                  width=8, font=(f, 11)).grid(row=5, column=3, sticky="w")
        lab(6, 0, "Initials:")
        ttk.Entry(self, textvariable=var("initials", ln["initials"]), width=6,
                  font=(f, 11)).grid(row=6, column=1, sticky="w")
        ticks = tk.Frame(self, bg=BG)
        ticks.grid(row=7, column=0, columnspan=4, sticky="w", pady=(8, 0))
        self.transfer_var = tk.BooleanVar(value=bool(ln["is_transfer"]))
        self.staff_var = tk.BooleanVar(value=bool(ln["is_staff_meal"]))
        ttk.Checkbutton(ticks, text="Transfer (house-made, kept out of food cost)",
                        variable=self.transfer_var).pack(anchor="w")
        ttk.Checkbutton(ticks, text="Staff Meal", variable=self.staff_var).pack(anchor="w")
        self.msg = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(f, 10), justify="left",
                            wraplength=460)
        self.msg.grid(row=8, column=0, columnspan=4, sticky="w", pady=(6, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=9, column=0, columnspan=4, sticky="e", pady=(12, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=(8, 0))
        self._item = self.by_name.get(ln["item_name"]) or (
            db.get_item(ln["item_id"]) if ln["item_id"] else None)
        self.update_units(keep=True)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        modal(self, self.app)
        self.item_cb.focus_set()

    def update_units(self, keep=False):
        values = pulls.unit_choices(self._item)
        self.unit_cb.configure(values=values, height=max(min(len(values), 14), 1))
        cur = self.vars["unit"].get()
        if not (keep and cur) and cur not in values:
            self.vars["unit"].set(values[0] if values else "")

    def on_item(self):
        item = self.by_name.get(self.vars["item_name"].get().strip())
        if item is None or item is self._item:
            return
        self._item = item
        self.vars["location"].set(item["area"])
        self.vars["unit"].set(item["unit"] or "")
        self.transfer_var.set(item["area"] == "House-Made")
        self.update_units()

    def save(self):
        data = {k: v.get() for k, v in self.vars.items()}
        item = self.by_name.get(data["item_name"].strip())
        data["item_id"] = item["id"] if item else None
        data["is_transfer"] = self.transfer_var.get()
        data["is_staff_meal"] = self.staff_var.get()
        try:
            self.app.db.save_pull_line(self.screen.day, self.line_no, data)
        except ValueError as e:
            self.msg.config(text=str(e))
            return False
        self.destroy()
        self.screen.refresh()
        iid = f"L{self.line_no}"
        if self.screen.tree.exists(iid):
            self.screen.tree.selection_set(iid)
            self.screen.tree.focus(iid)
            self.screen.tree.see(iid)
        return True


# ----------------------------------------------------------------------
class PrefillDialog(tk.Toplevel):
    """Pick the high-cost items printed on every sheet (up to 24), in sheet order."""

    def __init__(self, screen):
        super().__init__(screen.app)
        self.screen, self.app = screen, screen.app
        db = self.app.db
        f = self.app.family
        self.title("Pre-Filled Lines")
        self.configure(bg=BG, padx=22, pady=16)
        self.resizable(False, False)
        tk.Label(self, text="Pre-Filled Lines", bg=BG, fg=CHARCOAL,
                 font=(f, 12, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        tk.Label(self, text="High-cost items printed on every sheet, sorted by location. Leave "
                 f"staples off. Up to {pulls.SHEET_LINES}.", bg=BG, fg=STEEL, font=(f, 10),
                 wraplength=560, justify="left").grid(row=1, column=0, columnspan=3,
                                                      sticky="w", pady=(2, 10))
        self.items = pulls.store_items(db)
        tk.Label(self, text="Storeroom Items", bg=BG, fg=CHARCOAL, font=(f, 10, "bold")).grid(
            row=2, column=0, sticky="w")
        tk.Label(self, text="On the Sheet", bg=BG, fg=CHARCOAL, font=(f, 10, "bold")).grid(
            row=2, column=2, sticky="w")
        self.left = tk.Listbox(self, width=30, height=14, font=(f, 11), exportselection=False)
        self.left.grid(row=3, column=0, sticky="nsew")
        mid = tk.Frame(self, bg=BG)
        mid.grid(row=3, column=1, padx=10)
        ttk.Button(mid, text="Add \u203a", command=self.add).pack(fill="x")
        ttk.Button(mid, text="\u2039 Remove", command=self.remove).pack(fill="x", pady=(6, 0))
        self.right = tk.Listbox(self, width=30, height=14, font=(f, 11), exportselection=False)
        self.right.grid(row=3, column=2, sticky="nsew")
        self.left.bind("<Double-1>", lambda e: self.add())
        self.right.bind("<Double-1>", lambda e: self.remove())
        self.chosen = list(db.pull_prefill_ids())
        self.msg = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(f, 10))
        self.msg.grid(row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=5, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=(8, 0))
        self.fill()
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        modal(self, self.app)

    @staticmethod
    def label(item):
        return f"{item['description']}  ({item['area']})"

    def sort_chosen(self):
        order = {a: i for i, a in enumerate(pulls.STORE_AREAS)}
        by_id = {i["id"]: i for i in self.items}
        self.chosen = [i for i in self.chosen if i in by_id]
        self.chosen.sort(key=lambda i: (order.get(by_id[i]["area"], 99),
                                        by_id[i]["description"].lower()))

    def fill(self):
        self.sort_chosen()
        by_id = {i["id"]: i for i in self.items}
        self.left_ids = [i["id"] for i in self.items if i["id"] not in self.chosen]
        self.left.delete(0, "end")
        for i in self.left_ids:
            self.left.insert("end", self.label(by_id[i]))
        self.right.delete(0, "end")
        for i in self.chosen:
            self.right.insert("end", self.label(by_id[i]))

    def add(self):
        sel = self.left.curselection()
        if not sel:
            return
        if len(self.chosen) >= pulls.SHEET_LINES:
            self.msg.config(text=f"The sheet has {pulls.SHEET_LINES} lines.")
            return
        self.chosen.append(self.left_ids[sel[0]])
        self.msg.config(text="")
        self.fill()

    def remove(self):
        sel = self.right.curselection()
        if not sel:
            return
        del self.chosen[sel[0]]
        self.msg.config(text="")
        self.fill()

    def save(self):
        try:
            self.app.db.set_pull_prefill(self.chosen)
        except ValueError as e:
            self.msg.config(text=str(e))
            return False
        self.destroy()
        self.screen.refresh()
        return True
