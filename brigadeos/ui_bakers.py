# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: Baker's Percentage calculator. 0.3.15 redesign: the math and the how-to are behind
buttons (the Total line stays in view), 12 ingredient rows with a searchable Inventory list
(free text still works), a Loaf/Rolls divider, a mini recipe preview, and Export to Recipes
(House-Made). Nothing is saved until Export to Recipes."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import bakers, units
from .db import friendly_number
from .labels import title_case
from .ui_common import (BG, CHARCOAL, LOW_FG, STEEL, grid_keys, modal, searchable_combo,
                        unit_combo)

ROWS = 12          # 0.3.15: was 8 (the plan asks for 12 to 15)


class BakersScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=10)
        self.app = app
        f = app.family
        self._dough = None
        self._after = None
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        from .ui import HomeScreen
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Baker's Percentage", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        # 0.3.15: Export to Recipes sits top right, where the "A calculator..." note was
        self.export_btn = ttk.Button(top, text="Export to Recipes", command=self.export)
        self.export_btn.pack(side="right")
        self.help_btn = ttk.Button(top, text="How It Works", command=self.show_help)
        self.help_btn.pack(side="right", padx=(0, 8))

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, pady=(6, 0))
        # 0.3.15: the right-hand help box is now a mini recipe preview. Packed first so a
        # 1024-wide window never squeezes it; the working area on the left takes the rest.
        right = tk.Frame(body, bg="#FFFFFF", padx=10, pady=10, highlightthickness=1,
                         highlightbackground="#D5D9DD")
        right.pack(side="right", fill="y", padx=(12, 0))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.preview_frame = right

        tk.Label(left, text="Type the weights. The Baker's % works out as you type.",
                 bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(anchor="w")
        tk.Label(left, text="Pick an Inventory item or type your own name. Flour is found by "
                 "its name, or tick Flour (tick more than one for two flours).", bg=BG,
                 fg=STEEL, font=(f, 9), justify="left", wraplength=540).pack(anchor="w",
                                                                              pady=(0, 4))
        grid = tk.Frame(left, bg=BG)
        grid.pack(anchor="w")
        self.unit = tk.StringVar(value="g")
        heads = [("Ingredient", 0), ("Weight", 1), ("Baker's %", 3), ("Flour (the 100%)", 4)]
        for text, col in heads:
            tk.Label(grid, text=title_case(text), bg=BG, fg=CHARCOAL,
                     font=(f, 10, "bold")).grid(row=0, column=col, sticky="w", padx=(0, 8))
        unit_combo(grid, self.unit, units.WEIGHT_UNITS, width=5).grid(row=0, column=2,
                                                                     sticky="w", padx=(0, 8))
        self.inventory_names = [i["description"] for i in app.db.list_items()]
        self.lines = []
        cells = []
        for i in range(ROWS):
            name, flour = tk.StringVar(), tk.BooleanVar()
            weight, pct = tk.StringVar(), tk.StringVar()
            # searchable Inventory list; free text is still allowed (state "normal")
            e_name = searchable_combo(grid, name, self.inventory_names, width=22)
            e_name.grid(row=i + 1, column=0, sticky="w", pady=1, padx=(0, 8))
            e_w = ttk.Entry(grid, textvariable=weight, width=10, justify="right")
            e_w.grid(row=i + 1, column=1, columnspan=2, sticky="w", padx=(0, 8))
            e_p = ttk.Entry(grid, textvariable=pct, width=9, justify="right")
            e_p.grid(row=i + 1, column=3, sticky="w", padx=(0, 8))
            cb = ttk.Checkbutton(grid, text="Flour", variable=flour)
            cb.grid(row=i + 1, column=4, sticky="w")
            ln = {"name": name, "flour": flour, "weight": weight, "pct": pct,
                  "flour_cb": cb, "pct_entry": e_p}
            self.lines.append(ln)
            cells.append([e_name, e_w, e_p])
            for var in (name, weight, flour):
                var.trace_add("write", lambda *a: self.live())
            pct.trace_add("write", lambda *a: self.schedule_preview())
        self.cells = cells
        grid_keys(cells)
        self.flour_note = tk.Label(left, text="", bg=BG, fg=CHARCOAL, font=(f, 10),
                                   anchor="w", justify="left")
        self.flour_note.pack(anchor="w", pady=(2, 0))
        self._busy = False

        batch = tk.Frame(left, bg=BG)
        batch.pack(anchor="w", pady=(6, 0))
        self.flour_w = tk.StringVar()
        tk.Label(batch, text=title_case("Flour Weight (Scale)"), bg=BG, fg=CHARCOAL,
                 font=(f, 10)).pack(side="left")
        self.flour_entry = ttk.Entry(batch, textvariable=self.flour_w, width=10)
        self.flour_entry.pack(side="left", padx=(4, 8))
        self.flour_entry.bind("<Return>", lambda e: (self.work_weights(), "break")[1])
        tk.Label(batch, text="(same unit as the weights)", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(side="left")
        btns = tk.Frame(left, bg=BG)          # its own row, so the left side stays narrow
        btns.pack(anchor="w", pady=(6, 0))
        ttk.Button(btns, text="Work Out %", command=self.work_pct).pack(side="left")
        ttk.Button(btns, text="Work Out Weights", command=self.work_weights).pack(
            side="left", padx=6)
        ttk.Button(btns, text="Clear", command=self.clear).pack(side="left")

        # 0.3.15: the straight divider: Loaf/Rolls and Weight of Each = dough / count
        div = tk.Frame(left, bg=BG)
        div.pack(anchor="w", pady=(8, 0))
        self.count = tk.StringVar()
        tk.Label(div, text=title_case("Loaf/Rolls"), bg=BG, fg=CHARCOAL, font=(f, 10)).pack(
            side="left")
        self.count_entry = ttk.Entry(div, textvariable=self.count, width=8, justify="right")
        self.count_entry.pack(side="left", padx=(4, 14))
        tk.Label(div, text=title_case("Weight of Each"), bg=BG, fg=CHARCOAL,
                 font=(f, 10)).pack(side="left")
        self.each = tk.Label(div, text="", bg=BG, fg=CHARCOAL, font=(f, 11, "bold"), width=12,
                             anchor="w")
        self.each.pack(side="left", padx=(6, 0))
        self.count.trace_add("write", lambda *a: self.refresh_each())

        # Total always in view; the step-by-step math opens from the button
        trow = tk.Frame(left, bg=BG)
        trow.pack(fill="x", pady=(8, 0))
        self.total = tk.Label(trow, text="", bg=BG, fg=CHARCOAL, font=(f, 12, "bold"),
                              anchor="w", justify="left")
        self.total.pack(side="left")
        self.math_open = False
        self.math_btn = ttk.Button(trow, text="Show the Math ▸", command=self.toggle_math,
                                   style="Small.TButton")
        self.math_btn.pack(side="right")
        self.steps = tk.Label(left, text="", bg=BG, fg=CHARCOAL, font=(f, 10), anchor="w",
                              justify="left", wraplength=540)     # packed by toggle_math
        self.error = tk.Label(left, text="", bg=BG, fg=LOW_FG, font=(f, 10), anchor="w",
                              justify="left", wraplength=540)
        self.error.pack(fill="x", pady=(2, 0))

        # ---- mini recipe preview (right) ----
        tk.Label(right, text="Recipe Preview", bg="#FFFFFF", fg=STEEL, font=(f, 9)).pack(
            anchor="w")
        self.recipe_name = tk.StringVar()
        self.recipe_entry = ne = ttk.Entry(right, textvariable=self.recipe_name, width=22, font=(f, 13, "bold"))
        ne.pack(anchor="w", pady=(2, 2))
        tk.Label(right, text="Name it here before you export.", bg="#FFFFFF", fg=STEEL,
                 font=(f, 9)).pack(anchor="w")
        self.recipe_name.trace_add("write", lambda *a: self.schedule_preview())
        self.prev = ttk.Treeview(right, columns=("name", "weight", "pct"), show="headings",
                                 selectmode="none", height=ROWS)
        for k, t, w, a in (("name", "Ingredient", 130, "w"), ("weight", "Weight", 70, "e"),
                           ("pct", "%", 64, "e")):
            self.prev.heading(k, text=t, anchor=a)
            self.prev.column(k, width=w, anchor=a, stretch=(k == "name"))
        self.prev.pack(anchor="w", pady=(8, 6), fill="x")
        self.prev_total = tk.Label(right, text="", bg="#FFFFFF", fg=CHARCOAL,
                                   font=(f, 10, "bold"), anchor="w", justify="left",
                                   wraplength=270)
        self.prev_total.pack(anchor="w", fill="x")
        self.prev_each = tk.Label(right, text="", bg="#FFFFFF", fg=CHARCOAL, font=(f, 10),
                                  anchor="w", justify="left", wraplength=270)
        self.prev_each.pack(anchor="w", fill="x")
        tk.Label(right, text="Export to Recipes saves this into House-Made.", bg="#FFFFFF",
                 fg=STEEL, font=(f, 9), wraplength=270, justify="left").pack(
                     anchor="w", pady=(6, 0))
        self.refresh_preview()

    # ------------------------------------------------------------------
    def _num(self, label, raw):
        raw = (raw or "").strip()
        if not raw:
            return None
        try:
            return friendly_number("x", raw)
        except ValueError:
            raise bakers.BakersError(f"{label} must be a number, like 650. You typed '{raw}'.")

    def _rows(self, field):
        out = []
        for ln in self.lines:
            name = ln["name"].get().strip()
            val = self._num(f"{title_case(field)} for {name or 'a line'}", ln[field].get())
            if not name and val is None:
                continue
            out.append({"name": name, "flour": ln["flour"].get(), field: val, "_ln": ln})
        return out

    def _pick_flour(self, rows):
        """Ticked lines, else a name with 'flour', else the first line (see bakers.pick_flour).
        Says which line is the 100%, so it is never a guess you cannot see."""
        picked, how = bakers.pick_flour(rows)
        names = ", ".join(r["name"] or "the first line" for r in picked if r["flour"])
        why = {"ticked": "ticked", "name": "found by its name",
               "first": "the first line (tick Flour to pick another)"}[how]
        self.flour_note.config(text=f"Flour (100%): {names}  ({why})" if names else "")
        for ln in self.lines:
            ln["pct_entry"].configure(style="TEntry")
        for r in picked:
            if r["flour"]:
                r["_ln"]["pct_entry"].configure(style="Flour.TEntry")
        return picked

    def _show(self, total, steps):
        self.error.config(text="")
        self.total.config(text=total)
        self.steps.config(text="\n".join(steps))

    def _fail(self, e):
        self._dough = None
        self.total.config(text="")
        self.steps.config(text="")
        self.error.config(text=str(e))
        self.refresh_each()
        self.schedule_preview()

    # ---- collapsible math, how-to popup ----
    def toggle_math(self):
        self.math_open = not self.math_open
        if self.math_open:
            self.steps.pack(fill="x", pady=(4, 0), before=self.error)
            self.math_btn.config(text="Hide the Math ▾")
        else:
            self.steps.pack_forget()
            self.math_btn.config(text="Show the Math ▸")

    def show_help(self):
        """The 'How baker's percentage works' text, in a popup (it used to fill the side)."""
        f = self.app.family
        win = tk.Toplevel(self.app)
        win.title("How Baker's Percentage Works")
        win.configure(bg="#FFFFFF", padx=18, pady=14)
        tk.Label(win, text=bakers.HOW_TO, bg="#FFFFFF", fg=CHARCOAL, font=(f, 10),
                 justify="left", wraplength=520, anchor="nw").pack(anchor="nw")
        ttk.Button(win, text="Close", command=win.destroy).pack(anchor="e", pady=(10, 0))
        win.bind("<Escape>", lambda e: win.destroy())
        self.help_win = win
        modal(win, self.app)
        return win

    # ---- preview + divider ----
    def schedule_preview(self):
        if self._after is None:
            try:
                self._after = self.after(60, self._run_preview)
            except tk.TclError:
                self._after = None

    def _run_preview(self):
        self._after = None
        try:
            self.refresh_preview()
        except tk.TclError:
            pass

    def refresh_each(self):
        u = self.unit.get()
        raw = (self.count.get() or "").strip()
        n = None
        if raw:
            try:
                n = friendly_number("x", raw)
            except ValueError:
                n = None
        each = bakers.weight_each(self._dough, n)
        self.each.config(text=f"{units.fmt(round(each, 1))} {u}" if each is not None else "")
        self.schedule_preview()

    def refresh_preview(self):
        if not hasattr(self, "prev"):
            return
        self.prev.delete(*self.prev.get_children())
        u = self.unit.get()
        for ln in self.lines:
            name, w, p = ln["name"].get().strip(), ln["weight"].get().strip(), ln["pct"].get().strip()
            if name or w:
                self.prev.insert("", "end", values=(name, f"{w} {u}".strip() if w else "",
                                                   f"{p}%" if p else ""))
        if self._dough is not None:
            self.prev_total.config(text=self.total.cget("text").replace("  ·  ", "\n"))
        else:
            self.prev_total.config(text="")
        raw = (self.count.get() or "").strip()
        each = self.each.cget("text")
        self.prev_each.config(text=f"{raw} × {each} each" if raw and each else "")

    # ---- the math ----
    def _clear_weight_pcts(self):
        """0.3.8: on a typo, the % worked out from the weights is cleared (not left showing an
        old answer next to the error). Lines with no weight keep their %, for % to weights."""
        self._busy = True
        try:
            for ln in self.lines:
                if ln["weight"].get().strip():
                    ln["pct"].set("")
        finally:
            self._busy = False

    def live(self):
        """0.3.7: weights first. As soon as a weight is typed or changed, the % of every line
        with a weight is worked out again. Lines with no weight yet are left alone, so the
        % to weights way still works."""
        if self._busy:
            return
        try:
            rows = [r for r in self._rows("weight") if r["weight"] is not None]
        except bakers.BakersError as e:
            self._clear_weight_pcts()
            return self._fail(e)
        if not rows:
            self.flour_note.config(text="")
            self.error.config(text="")
            self._dough = None
            self.refresh_each()
            return
        self.work_pct(rows)

    def work_pct(self, rows=None):
        try:
            if rows is None:
                rows = self._rows("weight")
            rows = self._pick_flour(rows)
            done, flour, dough, total_pct, steps = bakers.percentages(rows)
        except bakers.BakersError as e:
            self._clear_weight_pcts()
            return self._fail(e)
        u = self.unit.get()
        self._busy = True
        try:
            for r, src in zip(done, rows):
                src["_ln"]["pct"].set(bakers.pct_text(r["pct"]).replace(",", ""))
        finally:
            self._busy = False
        self._dough = dough
        self._show(f"Total {bakers.pct_text(total_pct)}%  ·  dough "
                   f"{units.fmt(round(dough, 1))} {u}", steps)
        self.refresh_each()

    def work_weights(self):
        try:
            rows = self._pick_flour(self._rows("pct"))
            fw = self._num(title_case("Flour weight"), self.flour_w.get())
            done, flour, dough, steps = bakers.weights(rows, fw, None)
        except bakers.BakersError as e:
            return self._fail(e)
        u = self.unit.get()
        self._busy = True
        try:
            for r, src in zip(done, rows):
                src["_ln"]["weight"].set(units.fmt_input(round(r["weight"], 1)))
                src["_ln"]["pct"].set(bakers.pct_text(r["pct"]).replace(",", ""))
        finally:
            self._busy = False
        self._dough = dough
        self._show(f"Flour {units.fmt(round(flour, 1))} {u}  ·  dough "
                   f"{units.fmt(round(dough, 1))} {u}", [s + "" for s in steps])
        self.refresh_each()

    def clear(self):
        self._busy = True
        for ln in self.lines:
            for k in ("name", "weight", "pct"):
                ln[k].set("")
            ln["flour"].set(False)
            ln["pct_entry"].configure(style="TEntry")
        self._busy = False
        self._dough = None
        self.flour_note.config(text="")
        self.flour_w.set("")
        self.count.set("")
        self.recipe_name.set("")
        self.total.config(text="")
        self.steps.config(text="")
        self.error.config(text="")
        self.refresh_each()

    # ---- Export to Recipes ----
    def export(self):
        """Hard block (an error box that lists what is missing) unless every typed ingredient
        is an Inventory item. Saves into House-Made as a prep recipe."""
        db = self.app.db
        try:
            rows = self._rows("weight")
            for r in rows:
                if r["weight"] is None:
                    raise bakers.BakersError(f"Type a weight for {r['name'] or 'every line'}.")
            n = self._num("Loaf/Rolls", self.count.get())
            rid = bakers.export_recipe(db, self.recipe_name.get(), rows, self.unit.get(), n)
        except bakers.BakersError as e:
            messagebox.showerror("Cannot export", str(e), parent=self)
            return None
        messagebox.showinfo(
            "Exported", f"'{self.recipe_name.get().strip()}' is saved in Recipes and in "
            "House-Made Inventory. Open it in Recipe Manager or Cost Cards; its cost comes "
            "from Inventory.", parent=self)
        return rid

    def destroy(self):
        if self._after is not None:
            try:
                self.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None
        super().destroy()
