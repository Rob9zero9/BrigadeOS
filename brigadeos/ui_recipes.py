# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Recipe Manager and Cost Cards: one dish record, two views (step 2)."""
import os
import subprocess
import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import costing, pdf, rules, units
from .ui_common import (ALLERGEN_FG, BG, CHARCOAL, LOW_BG, LOW_FG, STEEL, confirm,
                        modal)

UNIT_ORDER = {"weight": ["g", "kg", "oz", "lb"], "volume": ["ml", "L", "fl oz", "qt", "gal"],
              "count": ["each", "dozen", "case"], "case": ["case"]}


def money(app, v, small=False):
    if v is None:
        return "—"
    cur = app.db.currency() or ""
    if small and abs(v) < 1:
        return f"{cur}{v:,.4f}"
    return f"{cur}{v:,.2f}"


def item_dimension(db, item):
    try:
        return costing.item_cost_per_base(db, item)[0]
    except (costing.CostError, units.UnitError):
        if rules.is_house_made(item["area"]) and item.get("recipe_id"):
            r = db.get_recipe(item["recipe_id"])
            if r and r.get("yield_unit"):
                return units.dimension(r["yield_unit"])
        try:
            return units.dimension(item["unit"], item.get("pack_count"))
        except units.UnitError:
            return None


def open_file(path):
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: the system PDF viewer prints it
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


# ----------------------------------------------------------------------
class RecipeListScreen(tk.Frame):
    def __init__(self, parent, app, view):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app, self.view = app, view
        from .ui import HomeScreen
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Cost Cards" if view == "cost" else "Recipe Manager",
                 font=(app.family, 20, "bold"), fg=CHARCOAL, bg=BG).pack(side="left", padx=16)
        tk.Label(top, text="Each dish is one record: a Cost Card view and a Recipe view.",
                 font=(app.family, 10), fg=STEEL, bg=BG).pack(side="right")
        cols = [("name", "Dish", 300, "w"), ("station", "Station", 140, "w"),
                ("portions", "Portions", 80, "e"), ("portion", "Portion cost", 110, "e"),
                ("sell", "Selling price", 110, "e"), ("flag", "Allergen", 110, "w")]
        self.tree = ttk.Treeview(self, columns=[c[0] for c in cols], show="headings",
                                 selectmode="browse")
        for k, t, w, a in cols:
            self.tree.heading(k, text=t)
            self.tree.column(k, width=w, anchor=a, stretch=(k == "name"))
        self.tree.tag_configure("allergen", foreground=ALLERGEN_FG)
        self.tree.pack(fill="both", expand=True, pady=12)
        self.tree.bind("<Double-1>", lambda e: self.open())
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text="New dish", command=self.new).pack(side="left")
        ttk.Button(bar, text="Open", command=self.open).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete", command=self.delete).pack(side="left")
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for r in self.app.db.list_recipes():
            card = costing.cost_card(self.app.db, r["id"])
            flag = "Allergen" if card["allergens"] else ""
            self.tree.insert("", "end", iid=str(r["id"]), tags=("allergen",) if flag else (),
                             values=(r["name"], r["station"] or "", units.fmt(r["portions"]),
                                     money(self.app, card["portion_cost"]),
                                     money(self.app, card["selling_price"]), flag))

    def new(self):
        name = simpledialog.askstring("New dish", "Dish name:", parent=self)
        if name is None:
            return
        try:
            rid = self.app.db.add_recipe(name)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.app.show(DishScreen, rid, self.view)

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Dishes", "Click a dish first.", parent=self)
            return None
        return int(sel[0])

    def open(self):
        rid = self.selected()
        if rid:
            self.app.show(DishScreen, rid, self.view)

    def delete(self):
        rid = self.selected()
        if not rid:
            return
        r = self.app.db.get_recipe(rid)
        linked = self.app.db.house_item_for_recipe(rid)
        extra = (f"\n\nThe House-Made item '{linked['description']}' is linked to it. It will "
                 "lose its recipe cost until you type a cost or link another recipe."
                 if linked else "")
        if messagebox.askyesno("Delete dish", f"Delete '{r['name']}' (both views)?\n"
                               f"This cannot be undone.{extra}", icon="warning",
                               default="no", parent=self):
            self.app.db.delete_recipe(rid)
            self.refresh()


# ----------------------------------------------------------------------
class DishScreen(tk.Frame):
    def __init__(self, parent, app, recipe_id, view="recipe"):
        super().__init__(parent, bg=BG, padx=18, pady=12)
        self.app, self.rid, self.view = app, recipe_id, view
        self.system = tk.StringVar(value=units.DISPLAY_SYSTEMS[0])
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Dishes",
                   command=lambda: app.show(RecipeListScreen, self.view)).pack(side="left")
        self.name_var = tk.StringVar(value=self.recipe["name"])
        name = tk.Entry(top, textvariable=self.name_var, font=(f, 18, "bold"), fg=CHARCOAL,
                        bg=BG, relief="flat", width=16, highlightthickness=1,
                        highlightbackground="#D5D9DD")
        name.pack(side="left", padx=12)
        self.bind_save(name, "name", self.name_var)
        self.view_btns = {}
        for key, label in (("cost", "Cost Card"), ("recipe", "Recipe")):
            b = ttk.Button(top, text=label, command=lambda k=key: self.switch(k), width=10,
                           style="Small.TButton")
            b.pack(side="left", padx=(0 if key == "recipe" else 8, 0))
            self.view_btns[key] = b
        ttk.Button(top, text="Save PDF…", command=self.save_pdf,
                   style="Small.TButton").pack(side="right")
        ttk.Button(top, text="Print", command=self.print_view,
                   style="Small.TButton").pack(side="right", padx=6)
        ttk.Button(top, text="Scale…", command=lambda: ScaleDialog(self),
                   style="Small.TButton").pack(side="right")
        tools = tk.Frame(self, bg=BG)
        tools.pack(fill="x", pady=(6, 0))
        cb = ttk.Combobox(tools, textvariable=self.system, values=units.DISPLAY_SYSTEMS,
                          width=7, state="readonly")
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        tk.Label(tools, text="Show units (display only):", bg=BG, fg=STEEL,
                 font=(f, 10)).pack(side="right", padx=6)

        self.flag = tk.Label(self, text="", bg=LOW_BG, fg=LOW_FG, font=(f, 11, "bold"),
                             anchor="w", padx=10, pady=5)
        self.status = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(f, 10), anchor="w")
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, pady=(8, 0))
        self.status.pack(fill="x", side="bottom")
        self.switch(view)

    @property
    def recipe(self):
        return self.app.db.get_recipe(self.rid)

    # -- field auto-save --------------------------------------------------
    def bind_save(self, widget, field, var, numeric=False):
        def save(_e=None):
            val = var.get()
            cur = self.recipe[field]
            if str(cur if cur is not None else "") == val or \
               (numeric and cur is not None and val and _same(cur, val)):
                return
            try:
                self.app.db.update_recipe(self.rid, **{field: val})
                self.status.config(text="")
            except ValueError as e:
                self.status.config(text=str(e))
                return
            self.refresh()
        widget.bind("<FocusOut>", save)
        widget.bind("<Return>", save)
        if isinstance(widget, ttk.Combobox):
            widget.bind("<<ComboboxSelected>>", save)

    def entry(self, parent, label, field, width=8, numeric=True, row=0, col=0):
        tk.Label(parent, text=label, bg=BG, fg=CHARCOAL, font=(self.app.family, 10)).grid(
            row=row, column=col, sticky="w", padx=(0, 4), pady=2)
        v = self.recipe[field]
        var = tk.StringVar(value=units.fmt(v) if numeric and v is not None else (v or ""))
        e = ttk.Entry(parent, textvariable=var, width=width)
        e.grid(row=row, column=col + 1, sticky="w", padx=(0, 14), pady=2)
        self.bind_save(e, field, var, numeric)
        return e

    def combo(self, parent, field, values, row, col, default=None):
        var = tk.StringVar(value=self.recipe[field] or default or "")
        cb = ttk.Combobox(parent, textvariable=var, values=values, width=6, state="readonly")
        cb.grid(row=row, column=col, sticky="w", padx=(0, 14))
        self.bind_save(cb, field, var)
        return cb

    # -- views ------------------------------------------------------------
    def switch(self, view):
        self.view = view
        for k, b in self.view_btns.items():
            b.state(["pressed"] if k == view else ["!pressed"])
            b.configure(text=("● " if k == view else "") + ("Cost Card" if k == "cost" else "Recipe"))
        for w in self.body.winfo_children():
            w.destroy()
        (self.build_cost if view == "cost" else self.build_recipe)()
        self.refresh()

    def build_cost(self):
        f = self.app.family
        fields = tk.Frame(self.body, bg=BG)
        fields.pack(fill="x")
        self.entry(fields, "Portions", "portions", row=0, col=0)
        self.entry(fields, "Serving size", "serving_size", row=0, col=2)
        self.combo(fields, "serving_unit", rules.UNITS, 0, 4, "g")
        self.entry(fields, "Prepared by", "prepared_by", width=18, numeric=False, row=0, col=5)
        self.entry(fields, "Q-factor %", "q_factor_pct", row=1, col=0)
        self.entry(fields, "COGS %", "cogs_pct", row=1, col=2)
        self.entry(fields, "Menu price", "menu_price", row=1, col=4)
        self.entry(fields, "Batch yield", "yield_amount", row=1, col=6)
        self.combo(fields, "yield_unit", rules.WEIGHT_UNITS + rules.VOLUME_UNITS, 1, 8, "L")

        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, pady=(10, 0))
        left = tk.Frame(mid, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        cols = [("name", "Ingredient", 220, "w"), ("qty", "Unit qty", 70, "e"),
                ("size", "Unit size", 70, "w"), ("ucost", "Unit cost", 100, "e"),
                ("total", "Total cost", 90, "e"), ("main", "Main item", 70, "center")]
        # button bar first (packed to the bottom) so a long list never hides it
        bar = tk.Frame(left, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        self.lines = self.make_tree(left, cols, height=4)
        self.lines.bind("<Double-1>", self.dbl_line)
        for text, cmd in (("Add ingredient", self.add_costed), ("Edit", self.edit_line),
                          ("Remove", self.remove_line), ("Up", lambda: self.move_line(-1)),
                          ("Down", lambda: self.move_line(1)), ("Set main item", self.set_main)):
            ttk.Button(bar, text=text, command=cmd, style="Small.TButton", width=(len(text) + 1 if len(text) <= 8 else int(len(text) * 0.8) + 1)).pack(side="left", padx=(0, 6))

        right = tk.Frame(mid, bg="#FFFFFF", padx=16, pady=12, highlightthickness=1,
                         highlightbackground="#D5D9DD")
        right.pack(side="right", fill="y", padx=(14, 0))
        left.pack_forget()      # pack the list last: on a narrow window it shrinks, the
        left.pack(side="left", fill="both", expand=True)   # totals panel never gets cut off
        self.totals = {}
        for key, label, bold in (("food", "Food total", True), ("q", "Q-factor", False),
                                 ("after", "Total after Q-factor", True),
                                 ("portion", "Portion cost", True), ("cogs", "COGS", False),
                                 ("sell", "Suggested selling price", True),
                                 ("gp", "Gross Profit (suggested)", True)):
            row = tk.Frame(right, bg="#FFFFFF")
            row.pack(fill="x", pady=3)
            lab = tk.Label(row, text=label, bg="#FFFFFF", fg=CHARCOAL,
                           font=(f, 11, "bold" if bold else "normal"))
            lab.pack(side="left")
            val = tk.Label(row, text="", bg="#FFFFFF", fg=CHARCOAL,
                           font=(f, 11, "bold" if bold else "normal"), width=11, anchor="e")
            val.pack(side="right", padx=(18, 0))
            self.totals[key] = (lab, val)
        self.actuals = tk.Frame(right, bg="#FFFFFF")
        self.actuals.pack(fill="x")
        self.actual_rows = {}
        for key, label in (("menu", "Menu price"),
                           ("actual_pct", "Food cost at menu price"),
                           ("actual_gp", "Gross Profit (at menu price)")):
            row = tk.Frame(self.actuals, bg="#FFFFFF")
            row.pack(fill="x", pady=3)
            lab = tk.Label(row, text=label, bg="#FFFFFF", fg=CHARCOAL, font=(f, 11, "bold"))
            lab.pack(side="left")
            val = tk.Label(row, text="", bg="#FFFFFF", fg=CHARCOAL, font=(f, 11, "bold"),
                           width=11, anchor="e")
            val.pack(side="right", padx=(18, 0))
            self.actual_rows[key] = (lab, val)
        tk.Label(right, text="Seasonings and uncosted recipe\nlines are covered by the Q-factor.",
                 bg="#FFFFFF", fg=STEEL, font=(f, 9), justify="left").pack(anchor="w", pady=(10, 0))
        self.link_box = tk.Frame(right, bg="#FFFFFF")
        self.link_box.pack(fill="x", pady=(14, 0))

    def build_recipe(self):
        f = self.app.family
        fields = tk.Frame(self.body, bg=BG)
        fields.pack(fill="x")
        self.entry(fields, "Station", "station", width=16, numeric=False, row=0, col=0)
        self.entry(fields, "Portions", "portions", row=0, col=2)
        self.entry(fields, "Batch yield", "yield_amount", row=0, col=4)
        self.combo(fields, "yield_unit", rules.WEIGHT_UNITS + rules.VOLUME_UNITS, 0, 6, "L")
        self.entry(fields, "Hold at", "holding_temp", row=0, col=7)
        self.combo(fields, "holding_temp_unit", units.TEMP_UNITS, 0, 9, "°C")

        notes_box = tk.Frame(self.body, bg=BG)
        notes_box.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Label(notes_box, text="Notes (allergen details, label or shelf-life notes)", bg=BG,
                 fg=CHARCOAL, font=(f, 11, "bold")).pack(anchor="w", pady=(0, 2))
        self.notes = tk.Text(notes_box, height=4, font=(f, 11), wrap="word", relief="solid",
                             bd=1, highlightthickness=0)
        self.notes.pack(fill="x")
        self.notes.insert("1.0", self.recipe["notes"] or "")
        self.notes.bind("<FocusOut>", self.save_notes)
        self.notes.bind("<KeyRelease>", self.save_notes)

        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, pady=(10, 0))
        mid.columnconfigure(0, weight=1, uniform="half")
        mid.columnconfigure(1, weight=1, uniform="half")
        mid.rowconfigure(0, weight=1)
        left = tk.Frame(mid, bg=BG)
        left.grid(row=0, column=0, sticky="nsew")
        tk.Label(left, text="Ingredients", bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(anchor="w")
        # The button bar is packed BEFORE the list, so a long list can never push it off the
        # bottom of a small window (1024x768).
        bar = tk.Frame(left, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        self.lines = self.make_tree(left, [("amt", "Amount", 100, "e"),
                                           ("name", "Ingredient", 200, "w")], height=4)
        self.lines.tag_configure("text", foreground=STEEL)
        self.lines.bind("<Double-1>", self.dbl_line)
        bar1 = tk.Frame(bar, bg=BG)
        bar1.pack(fill="x")
        bar2 = tk.Frame(bar, bg=BG)
        bar2.pack(fill="x", pady=(4, 0))
        for row, text, cmd in ((bar1, "Add ingredient", self.add_costed),
                               (bar1, "Add uncosted line", self.add_text),
                               (bar2, "Edit", self.edit_line), (bar2, "Remove", self.remove_line),
                               (bar2, "Up", lambda: self.move_line(-1)),
                               (bar2, "Down", lambda: self.move_line(1))):
            ttk.Button(row, text=text, command=cmd, style="Small.TButton", width=(len(text) + 1 if len(text) <= 8 else int(len(text) * 0.8) + 1)).pack(side="left", padx=(0, 4))

        right = tk.Frame(mid, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        head = tk.Frame(right, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text="Method", bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(side="left")
        # Add step lives in the header too, so it is always on screen however long the list gets.
        self.add_step_top = ttk.Button(head, text="+ Add step", command=self.add_step,
                                       style="Small.TButton")
        self.add_step_top.pack(side="right")
        tk.Label(head, text="  (double-click or right-click a step)", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(side="left")
        self.step_bar = bar = tk.Frame(right, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        self.steps = self.make_tree(right, [("n", "#", 30, "e"), ("text", "Step", 200, "w"),
                                            ("temp", "Temp", 125, "w"), ("time", "Time", 60, "w")],
                                    height=4)
        self.steps.configure(style="Steps.Treeview")
        self.steps.bind("<Double-1>", self.dbl_step)
        for seq in self.RIGHT_CLICK:
            self.steps.bind(seq, self.step_menu)
        self.steps.bind("<Configure>", self._on_steps_resize)
        self._steps_last_width = 0
        self.step_buttons = {}
        for text, cmd in (("Add step", self.add_step), ("Edit", self.edit_step),
                          ("Remove", self.remove_step), ("Up", lambda: self.move_step(-1)),
                          ("Down", lambda: self.move_step(1))):
            b = ttk.Button(bar, text=text, command=cmd, style="Small.TButton", width=(len(text) + 1 if len(text) <= 8 else int(len(text) * 0.8) + 1))
            b.pack(side="left", padx=(0, 4))
            self.step_buttons[text] = b

    # Right mouse button: Button-3 on Windows and Linux; Button-2 and Control-click on a Mac.
    RIGHT_CLICK = (("<Button-3>",) if sys.platform != "darwin"
                   else ("<Button-2>", "<Control-Button-1>", "<Button-3>"))

    def save_notes(self, _e=None):
        text = self.notes.get("1.0", "end-1c")
        if text != (self.recipe["notes"] or ""):
            self.app.db.update_recipe(self.rid, notes=text)

    def make_tree(self, parent, cols, height):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="both", expand=True)
        tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings",
                            selectmode="browse", height=height)
        for k, t, w, a in cols:
            tree.heading(k, text=t)
            tree.column(k, width=w, anchor=a, stretch=(k in ("name", "text")))
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return tree

    # -- refresh ----------------------------------------------------------
    def shown(self, amount, unit, pack_count=None):
        v, u = units.display(amount, unit, self.system.get(), pack_count)
        return v, u

    def refresh(self):
        db = self.app.db
        card = costing.cost_card(db, self.rid)
        self.card = card
        if card["allergens"]:
            self.flag.config(text="⚠ Allergen flag: uses " + ", ".join(card["allergens"]) +
                             " (House-Made, allergen box checked). Write the details in the notes.")
            self.flag.pack(fill="x", before=self.body, pady=(6, 0))
        else:
            self.flag.pack_forget()
        self.status.config(text="  ·  ".join("Not costed: " + e for e in card["errors"]))
        sel = self.lines.selection()
        self.lines.delete(*self.lines.get_children())
        if self.view == "cost":
            for c in card["lines"]:
                v, u = self.shown(c["amount"], c["unit"], c["pack_count"])
                uc = (None if c["unit_cost"] is None else
                      c["unit_cost"] * units.convert(1.0, u, c["unit"], c["pack_count"]))
                self.lines.insert("", "end", iid=str(c["line"]["id"]), values=(
                    c["name"], units.fmt(v), u,
                    "—" if uc is None else f"{money(self.app, uc, True)}/{u}",
                    money(self.app, c["total"]), "★" if c["main"] else ""))
            t = self.totals
            t["food"][1].config(text=money(self.app, card["food_total"]))
            t["q"][0].config(text=f"Q-factor {units.fmt(card['q_pct'])}%")
            t["q"][1].config(text=money(self.app, card["q_money"]))
            t["after"][1].config(text=money(self.app, card["total_after_q"]))
            t["portion"][0].config(text=f"Portion cost (÷ {units.fmt(card['portions'])})")
            t["portion"][1].config(text=money(self.app, card["portion_cost"]))
            t["cogs"][0].config(text=f"COGS {units.fmt(card['cogs_pct'])}%")
            t["sell"][0].config(text="Suggested selling price")
            t["sell"][1].config(text=money(self.app, card["selling_price"]))
            t["gp"][0].config(text="Gross Profit (suggested)")
            t["gp"][1].config(text=money(self.app, card["gross_profit"]))
            if card["menu_price"] is not None:
                self.actuals.pack(fill="x")
                self.actual_rows["menu"][1].config(text=money(self.app, card["menu_price"]))
                self.actual_rows["actual_pct"][1].config(
                    text=f"{units.fmt(card['actual_food_cost_pct'])}%")
                self.actual_rows["actual_gp"][1].config(
                    text=money(self.app, card["actual_gross_profit"]))
            else:
                self.actuals.pack_forget()
            self.refresh_link()
        else:
            costed = {c["line"]["id"]: c for c in card["lines"]}
            for ln in db.list_lines(self.rid):
                if ln["kind"] == "costed":
                    c = costed[ln["id"]]
                    v, u = self.shown(c["amount"], c["unit"], c["pack_count"])
                    self.lines.insert("", "end", iid=str(ln["id"]),
                                      values=(f"{units.fmt(v)} {u}", c["name"]))
                else:
                    self.lines.insert("", "end", iid=str(ln["id"]), tags=("text",),
                                      values=("", ln["text"] + "   (not costed)"))
            ssel = self.steps.selection()
            self.steps.delete(*self.steps.get_children())
            wrap_w = max(int(self.steps.column("text", "width") or 200) - 12, 160)
            lines_max = 1
            for i, st in enumerate(db.list_steps(self.rid), 1):
                wrapped = self.wrap_step(st["text"], wrap_w)
                lines_max = max(lines_max, wrapped.count("\n") + 1)
                self.steps.insert("", "end", iid=str(st["id"]), values=(
                    i, wrapped, units.both_temps(st["temp"], st["temp_unit"]),
                    units.time_text(st["time"], st["time_unit"])))
            style = ttk.Style(self)
            style.configure("Steps.Treeview", rowheight=20 * lines_max + 10)
            self.reselect(self.steps, ssel)
        self.reselect(self.lines, sel)

    @staticmethod
    def reselect(tree, sel):
        if sel and tree.exists(sel[0]):
            tree.selection_set(sel[0])

    def _on_steps_resize(self, event):
        if self.view != "recipe" or not hasattr(self, "steps"):
            return
        w = event.width
        if abs(w - getattr(self, "_steps_last_width", 0)) < 20:
            return
        self._steps_last_width = w
        if getattr(self, "_rewrapping", False):
            return
        self._rewrapping = True
        self._rewrap_job = self.after(50, self._rewrap_steps)

    def destroy(self):
        job = getattr(self, "_rewrap_job", None)
        if job:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
        super().destroy()

    def _rewrap_steps(self):
        try:
            if self.view == "recipe" and hasattr(self, "steps"):
                self.refresh()
        finally:
            self._rewrapping = False

    def wrap_step(self, text, pixel_width):
        """Wrap a method step so the full text shows in the list, not just one line.
        Word widths are measured once and remembered: measuring is slow on some machines."""
        text = (text or "").replace("\n", " ").strip()
        if not text:
            return ""
        font = getattr(self, "_wrap_font", None)
        if font is None:
            font = self._wrap_font = tkfont.Font(root=self, font=(self.app.family, 11))
            self._word_w = {}
            self._space_w = font.measure(" ")
        widths = self._word_w

        def width(word):
            if word not in widths:
                widths[word] = font.measure(word)
            return widths[word]

        lines, current, cur_w = [], "", 0
        for word in text.split():
            w = width(word)
            trial_w = (cur_w + self._space_w + w) if current else w
            if trial_w <= pixel_width or not current:
                current = (current + " " + word) if current else word
                cur_w = trial_w
            else:
                lines.append(current)
                current, cur_w = word, w
        if current:
            lines.append(current)
        return "\n".join(lines)

    def refresh_link(self):
        for w in self.link_box.winfo_children():
            w.destroy()
        f = self.app.family
        item = self.app.db.house_item_for_recipe(self.rid)
        if item:
            c, b, _ = costing.effective_house_cost(self.app.db, item)
            cost = f"{money(self.app, c)}/{b}" if c is not None else "set the batch yield"
            tk.Label(self.link_box, text=f"House-Made item:\n{item['description']}  ·  {cost}",
                     bg="#FFFFFF", fg=CHARCOAL, font=(f, 10), justify="left").pack(anchor="w")
        else:
            ttk.Button(self.link_box, text="Make House-Made item",
                       command=self.make_house_item).pack(anchor="w")

    # -- actions ----------------------------------------------------------
    def selected(self, tree):
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("BrigadeOS", "Click a line first.", parent=self)
            return None
        return int(sel[0])

    def add_costed(self):
        IngredientDialog(self, None)

    def add_text(self):
        text = simpledialog.askstring("Uncosted line",
                                      "Line (for example: salt and pepper to taste):", parent=self)
        if text is None:
            return
        try:
            self.app.db.add_text_line(self.rid, text)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
        self.refresh()

    def edit_line(self):
        lid = self.selected(self.lines)
        if lid is None:
            return
        line = self.app.db.get_line(lid)
        if line["kind"] == "costed":
            IngredientDialog(self, line)
            return
        text = simpledialog.askstring("Uncosted line", "Line:", initialvalue=line["text"],
                                      parent=self)
        if text is not None:
            try:
                self.app.db.update_line(lid, text=text)
            except ValueError as e:
                messagebox.showerror("Cannot save", str(e), parent=self)
            self.refresh()

    def remove_line(self):
        lid = self.selected(self.lines)
        if lid is not None and messagebox.askyesno("Remove", "Remove this line from the dish?",
                                                   parent=self):
            self.app.db.delete_line(lid)
            self.refresh()

    def move_line(self, d):
        lid = self.selected(self.lines)
        if lid is not None:
            self.app.db.move("recipe_lines", lid, d)
            self.refresh()

    def set_main(self):
        lid = self.selected(self.lines)
        if lid is not None:
            self.app.db.set_main_line(self.rid, lid)
            self.refresh()

    def add_step(self):
        StepDialog(self, None)

    def edit_step(self):
        sid = self.selected(self.steps)
        if sid is not None:
            StepDialog(self, self.step_row(sid))

    def step_row(self, sid):
        return [s for s in self.app.db.list_steps(self.rid) if s["id"] == sid][0]

    def insert_step(self, where):
        sid = self.selected(self.steps)
        if sid is not None:
            StepDialog(self, None, insert=(sid, where))

    def remove_step(self):
        sid = self.selected(self.steps)
        if sid is not None and confirm(self, "Remove", "Remove this step?", icon="question"):
            self.app.db.delete_step(sid)
            self.refresh()

    def move_step(self, d):
        sid = self.selected(self.steps)
        if sid is not None:
            self.app.db.move("method_steps", sid, d)
            self.refresh()

    def select_step(self, sid):
        if sid is not None and self.steps.exists(str(sid)):
            self.steps.selection_set(str(sid))
            self.steps.see(str(sid))

    def dbl_step(self, event):
        """Double-click a step to edit it. Double-clicking empty space does nothing."""
        row = self.steps.identify_row(event.y)
        if row:
            self.steps.selection_set(row)
            self.edit_step()

    def dbl_line(self, event):
        row = self.lines.identify_row(event.y)
        if row:
            self.lines.selection_set(row)
            self.edit_line()

    def build_step_menu(self, iid):
        """The right-click menu for a step (iid), or just 'Add step' on empty space."""
        menu = tk.Menu(self, tearoff=0)
        if not iid:
            menu.add_command(label="Add step", command=self.add_step)
            return menu
        ids = list(self.steps.get_children())
        first, last = ids and iid == ids[0], ids and iid == ids[-1]
        menu.add_command(label="Edit", command=self.edit_step)
        menu.add_command(label="Delete", command=self.remove_step)
        menu.add_separator()
        menu.add_command(label="Insert step above", command=lambda: self.insert_step("above"))
        menu.add_command(label="Insert step below", command=lambda: self.insert_step("below"))
        menu.add_separator()
        menu.add_command(label="Move up", command=lambda: self.move_step(-1),
                         state="disabled" if first else "normal")
        menu.add_command(label="Move down", command=lambda: self.move_step(1),
                         state="disabled" if last else "normal")
        return menu

    def step_menu(self, event):
        iid = self.steps.identify_row(event.y)
        if iid:
            self.steps.selection_set(iid)
            self.steps.focus(iid)
        self.step_popup = self.build_step_menu(iid)
        try:
            self.step_popup.tk_popup(event.x_root, event.y_root)
        finally:
            self.step_popup.grab_release()
        return "break"

    def make_house_item(self):
        r = self.recipe
        if not r.get("yield_amount") or not r.get("yield_unit"):
            messagebox.showinfo("House-Made item", "Set the batch yield first (for example "
                                "5 L), so the cost per L or kg can be worked out.", parent=self)
            return
        basis = "L" if units.dimension(r["yield_unit"]) == "volume" else "kg"
        self.app.db.add_item(dict(area=rules.HOUSE_MADE, description=r["name"], on_hand=0,
                                  unit=basis, recipe_id=self.rid))
        self.refresh()

    # -- printing ---------------------------------------------------------
    def write_pdf(self, path, factor=1.0, view=None):
        fn = pdf.cost_card_pdf if (view or self.view) == "cost" else pdf.recipe_pdf
        fn(self.app.db, self.rid, path, self.system.get(), factor)

    def default_name(self, view=None, factor=1.0):
        label = "Cost Card" if (view or self.view) == "cost" else "Recipe"
        safe = "".join(ch for ch in self.recipe["name"] if ch not in '\\/:*?"<>|').strip()
        return f"{safe} - {label}" + (f" x{units.fmt(factor)}" if factor != 1 else "") + ".pdf"

    def save_pdf(self, factor=1.0, view=None):
        downloads = os.path.join(os.path.expanduser("~"), "Downloads")
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialdir=downloads if os.path.isdir(downloads) else os.path.expanduser("~"),
            initialfile=self.default_name(view, factor))
        if path:
            self.write_pdf(path, factor, view)
            self.status.config(text=f"Saved {path}", fg=STEEL)

    def print_view(self, factor=1.0, view=None):
        path = os.path.join(tempfile.gettempdir(), self.default_name(view, factor))
        self.write_pdf(path, factor, view)
        try:
            open_file(path)  # opens in the PDF viewer, where you press Print
        except OSError as e:
            messagebox.showerror("Print", f"Saved {path} but could not open it: {e}", parent=self)


def _same(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except ValueError:
        return False


# ----------------------------------------------------------------------
class IngredientDialog(tk.Toplevel):
    def __init__(self, screen, line):
        super().__init__(screen.app)
        self.screen, self.line, self.db = screen, line, screen.app.db
        self.title("Edit ingredient" if line else "Add ingredient")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = screen.app.family
        self.items = [i for i in self.db.list_items() if i.get("recipe_id") != screen.rid]
        self.labels = [f"{i['description']}  ({i['area']})" for i in self.items]
        self.item_var = tk.StringVar()
        self.amount = tk.StringVar(value=units.fmt(line["amount"]) if line else "")
        self.unit = tk.StringVar(value=line["unit"] if line else "")
        tk.Label(self, text="Inventory item", bg=BG, font=(f, 11)).grid(row=0, column=0, sticky="w")
        self.item_cb = ttk.Combobox(self, textvariable=self.item_var, values=self.labels,
                                    width=40, state="readonly")
        self.item_cb.grid(row=0, column=1, columnspan=2, sticky="w", pady=4)
        tk.Label(self, text="Amount", bg=BG, font=(f, 11)).grid(row=1, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.amount, width=12).grid(row=1, column=1, sticky="w")
        self.unit_cb = ttk.Combobox(self, textvariable=self.unit, width=8, state="readonly")
        self.unit_cb.grid(row=1, column=2, sticky="w", padx=8)
        self.weight_note = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10),
                                    justify="left", wraplength=270)
        self.weight_note.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.preview = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), justify="left")
        self.preview.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=4, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=8)
        if line:
            for i, it in enumerate(self.items):
                if it["id"] == line["item_id"]:
                    self.item_var.set(self.labels[i])
        self.item_cb.bind("<<ComboboxSelected>>", lambda e: self.on_item())
        self.unit_cb.bind("<<ComboboxSelected>>", lambda e: self.update_preview())
        self.amount.trace_add("write", lambda *a: self.update_preview())
        self.on_item(keep_unit=bool(line))
        modal(self, screen.app)

    def current_item(self):
        lab = self.item_var.get()
        return self.items[self.labels.index(lab)] if lab in self.labels else None

    def allowed_units(self, item):
        """Units offered for this item. A counted item that has a can weight entered can also
        be used by 'can' (one pack unit, the same as each) and by g, kg, oz and lb."""
        dim = item_dimension(self.db, item)
        allowed = list(UNIT_ORDER.get(dim, rules.UNITS))
        if dim == "count" and not item.get("pack_count"):
            allowed = ["each", "dozen"]
        if dim == "count" and costing.can_weight(item):
            allowed = [u for u in ("each", "can", "dozen", "case") if u in allowed or u == "can"]
            allowed += units.WEIGHT_PICK
        return allowed

    def on_item(self, keep_unit=False):
        item = self.current_item()
        if not item:
            return
        allowed = self.allowed_units(item)
        self.unit_cb.configure(values=allowed)
        if not keep_unit or self.unit.get() not in allowed:
            self.unit.set(allowed[0])
        self.weight_note.config(text=costing.weight_note(item) if "lb" in allowed
                                and item_dimension(self.db, item) == "count" else "")
        self.update_preview()

    def update_preview(self):
        item = self.current_item()
        if not item:
            return
        try:
            amt = float(self.amount.get())
            c = costing.line_cost(self.db, dict(item_id=item["id"], amount=amt,
                                                unit=self.unit.get()), 1.0, {self.screen.rid})
            self.preview.config(text=f"{units.fmt(amt)} {self.unit.get()} × "
                                f"{money(self.screen.app, c['unit_cost'], True)}/{self.unit.get()}"
                                f" = {money(self.screen.app, c['total'])}")
        except (ValueError, costing.CostError, units.UnitError) as e:
            self.preview.config(text=str(e) if isinstance(e, costing.CostError) else "")

    def save(self):
        item = self.current_item()
        if not item:
            messagebox.showerror("Cannot save", "Pick an inventory item.", parent=self)
            return
        try:
            if self.line:
                self.db.update_line(self.line["id"], item_id=item["id"],
                                    amount=self.amount.get(), unit=self.unit.get())
            else:
                self.db.add_costed_line(self.screen.rid, item["id"], self.amount.get(),
                                        self.unit.get())
        except (ValueError, units.UnitError) as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.destroy()
        self.screen.refresh()


class StepDialog(tk.Toplevel):
    """Add / edit / insert a method step. Cancel (or Esc, or closing the window) always just
    closes it: nothing is checked or saved."""
    def __init__(self, screen, step, insert=None):
        super().__init__(screen.app)
        self.screen, self.step, self.insert, self.db = screen, step, insert, screen.app.db
        if step:
            self.title("Edit step")
        elif insert:
            self.title(f"Insert step {insert[1]}")
        else:
            self.title("Add step")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = screen.app.family
        tk.Label(self, text="Step (write any equipment in the step)", bg=BG,
                 font=(f, 11)).grid(row=0, column=0, columnspan=4, sticky="w")
        self.text = tk.Text(self, width=56, height=4, font=(f, 11), wrap="word", relief="solid", bd=1)
        self.text.grid(row=1, column=0, columnspan=4, pady=(2, 10))
        if step:
            self.text.insert("1.0", step["text"])
        self.temp = tk.StringVar(value=units.fmt(step["temp"]) if step and step["temp"] is not None else "")
        self.temp_u = tk.StringVar(value=(step and step["temp_unit"]) or "°C")
        self.time = tk.StringVar(value=units.fmt(step["time"]) if step and step["time"] is not None else "")
        self.time_u = tk.StringVar(value=(step and step["time_unit"]) or "minutes")
        tk.Label(self, text="Temperature (optional)", bg=BG, font=(f, 11)).grid(row=2, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.temp, width=8).grid(row=2, column=1, sticky="w")
        ttk.Combobox(self, textvariable=self.temp_u, values=units.TEMP_UNITS, width=5,
                     state="readonly").grid(row=2, column=2, sticky="w", padx=6)
        self.both = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10))
        self.both.grid(row=2, column=3, sticky="w")
        tk.Label(self, text="Time (optional)", bg=BG, font=(f, 11)).grid(row=3, column=0, sticky="w", pady=4)
        ttk.Entry(self, textvariable=self.time, width=8).grid(row=3, column=1, sticky="w")
        ttk.Combobox(self, textvariable=self.time_u, values=units.TIME_UNITS, width=8,
                     state="readonly").grid(row=3, column=2, sticky="w", padx=6)
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=4, column=0, columnspan=4, sticky="w", pady=(14, 0))
        self.save_btn = ttk.Button(bar, text="Save", command=self.save)
        self.save_btn.pack(side="left")
        self.cancel_btn = ttk.Button(bar, text="Cancel", command=self.cancel)
        self.cancel_btn.pack(side="left", padx=8)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda e: self.cancel())
        for v in (self.temp, self.temp_u):
            v.trace_add("write", lambda *a: self.show_both())
        self.show_both()
        modal(self, screen.app)
        self.text.focus_set()

    def cancel(self):
        """Close without checking or saving anything."""
        self.destroy()

    def show_both(self):
        try:
            self.both.config(text=units.both_temps(float(self.temp.get()), self.temp_u.get()))
        except ValueError:
            self.both.config(text="")

    def save(self):
        args = (self.text.get("1.0", "end-1c"), self.temp.get(), self.temp_u.get(),
                self.time.get(), self.time_u.get())
        try:
            if self.step:
                self.db.update_step(self.step["id"], *args)
                sid = self.step["id"]
            elif self.insert:
                sid = self.db.insert_step(self.screen.rid, self.insert[0], self.insert[1], *args)
            else:
                sid = self.db.add_step(self.screen.rid, *args)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.destroy()
        self.screen.refresh()
        self.screen.select_step(sid)


class ScaleDialog(tk.Toplevel):
    """Scale factor = new main-item weight ÷ original. Prints a new page; the saved dish
    stays as it was (spec section 7)."""
    def __init__(self, screen):
        super().__init__(screen.app)
        self.screen, self.db = screen, screen.app.db
        self.title("Scale dish")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = screen.app.family
        r = screen.recipe
        self.mode = tk.StringVar(value="main")
        main = self.db.get_line(r["main_line_id"]) if r["main_line_id"] else None
        self.main = main
        main_txt = "no main item set (use Set main item on the Cost Card)"
        if main:
            main_txt = f"{self.db.get_item(main['item_id'])['description']}, " \
                       f"{units.fmt(main['amount'])} {main['unit']}"
        ttk.Radiobutton(self, text=f"By main item: {main_txt}", variable=self.mode, value="main",
                        command=self.on_mode).grid(row=0, column=0, columnspan=3, sticky="w")
        batch_txt = (f"{units.fmt(r['yield_amount'])} {r['yield_unit']}" if r["yield_amount"]
                     else "no batch yield set")
        ttk.Radiobutton(self, text=f"By total batch: {batch_txt}", variable=self.mode,
                        value="batch", command=self.on_mode).grid(row=1, column=0, columnspan=3,
                                                                  sticky="w", pady=(2, 10))
        tk.Label(self, text="New amount", bg=BG, font=(f, 11)).grid(row=2, column=0, sticky="w")
        self.amount = tk.StringVar()
        self.unit = tk.StringVar()
        ttk.Entry(self, textvariable=self.amount, width=10).grid(row=2, column=1, sticky="w")
        self.unit_cb = ttk.Combobox(self, textvariable=self.unit, width=7, state="readonly")
        self.unit_cb.grid(row=2, column=2, sticky="w", padx=6)
        self.math = tk.Label(self, text="", bg=BG, fg=CHARCOAL, font=(f, 11), justify="left")
        self.math.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 4))
        self.preview = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), justify="left")
        self.preview.grid(row=4, column=0, columnspan=3, sticky="w")
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=5, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(bar, text="Save scaled recipe PDF…",
                   command=lambda: self.out("recipe")).pack(side="left")
        ttk.Button(bar, text="Save scaled cost card PDF…",
                   command=lambda: self.out("cost")).pack(side="left", padx=8)
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="left")
        self.amount.trace_add("write", lambda *a: self.update_math())
        self.unit_cb.bind("<<ComboboxSelected>>", lambda e: self.update_math())
        self.on_mode()
        modal(self, screen.app)

    def on_mode(self):
        r = self.screen.recipe
        if self.mode.get() == "main" and self.main:
            item = self.db.get_item(self.main["item_id"])
            dim = units.dimension(self.main["unit"], item.get("pack_count"))
            self.unit_cb.configure(values=UNIT_ORDER[dim])
            self.unit.set(self.main["unit"])
            self.amount.set(units.fmt(self.main["amount"]).replace(",", ""))
        elif self.mode.get() == "batch" and r["yield_unit"]:
            self.unit_cb.configure(values=UNIT_ORDER[units.dimension(r["yield_unit"])])
            self.unit.set(r["yield_unit"])
            self.amount.set(units.fmt(r["yield_amount"]).replace(",", ""))
        self.update_math()

    def factor(self):
        fn = (costing.scale_factor_by_main if self.mode.get() == "main"
              else costing.scale_factor_by_batch)
        return fn(self.db, self.screen.rid, float(self.amount.get()), self.unit.get())

    def update_math(self):
        try:
            k = self.factor()
        except (ValueError, costing.CostError, units.UnitError) as e:
            self.math.config(text=str(e) if not isinstance(e, ValueError) or
                             isinstance(e, costing.CostError) else "Type the new amount.")
            self.preview.config(text="")
            return
        r = self.screen.recipe
        if self.mode.get() == "main":
            orig_amt, orig_unit = self.main["amount"], self.main["unit"]
        else:
            orig_amt, orig_unit = r["yield_amount"], r["yield_unit"]
        new_in_orig = units.convert(float(self.amount.get()), self.unit.get(), orig_unit)
        self.math.config(text=f"Scale factor = new ÷ original = {units.fmt(new_in_orig)} "
                         f"{orig_unit} ÷ {units.fmt(orig_amt)} {orig_unit} = {units.fmt(k)}")
        card = costing.cost_card(self.db, self.screen.rid, k)
        lines = [f"{units.fmt(c['amount'])} {c['unit']}  {c['name']}" for c in card["lines"][:8]]
        self.preview.config(text="\n".join(lines) + f"\nPortions: {units.fmt(card['portions'])}"
                            f"   ·   Food total: {money(self.screen.app, card['food_total'])}")

    def out(self, view):
        try:
            k = self.factor()
        except (ValueError, costing.CostError, units.UnitError) as e:
            messagebox.showerror("Scale", str(e), parent=self)
            return
        self.screen.save_pdf(factor=k, view=view)
