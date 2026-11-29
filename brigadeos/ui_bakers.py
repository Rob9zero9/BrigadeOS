# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: Baker's Percentage calculator, with a short how-to and a worked example.
A calculator only: it never changes a saved recipe."""
import tkinter as tk
from tkinter import ttk

from . import bakers, units
from .db import friendly_number
from .labels import title_case
from .ui_common import BG, CHARCOAL, LOW_FG, STEEL, grid_keys, unit_combo

ROWS = 8


class BakersScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        from .ui import HomeScreen
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Baker's Percentage", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        tk.Label(top, text="A calculator: it never changes your saved recipes.",
                 font=(f, 10), fg=STEEL, bg=BG).pack(side="right")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, pady=(12, 0))
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        right = tk.Frame(body, bg="#FFFFFF", padx=16, pady=12, highlightthickness=1,
                         highlightbackground="#D5D9DD")
        right.pack(side="right", fill="y", padx=(14, 0))
        tk.Label(right, text=bakers.HOW_TO, bg="#FFFFFF", fg=CHARCOAL, font=(f, 10),
                 justify="left", wraplength=400, anchor="nw").pack(anchor="nw")

        tk.Label(left, text="Type the weights. The Baker's % works out as you type.",
                 bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(anchor="w")
        tk.Label(left, text="The flour line is found by its name (any name with \"flour\" in "
                 "it), or the first line. Tick Flour to pick it yourself; tick more than one "
                 "for two flours.", bg=BG, fg=STEEL, font=(f, 10), justify="left",
                 wraplength=560).pack(anchor="w", pady=(0, 6))
        grid = tk.Frame(left, bg=BG)
        grid.pack(anchor="w")
        self.unit = tk.StringVar(value="g")
        heads = [("Ingredient", 0), ("Weight", 1), ("Baker's %", 3), ("Flour (the 100%)", 4)]
        for text, col in heads:
            tk.Label(grid, text=title_case(text), bg=BG, fg=CHARCOAL,
                     font=(f, 10, "bold")).grid(row=0, column=col, sticky="w", padx=(0, 8))
        unit_combo(grid, self.unit, units.WEIGHT_UNITS, width=5).grid(row=0, column=2,
                                                                     sticky="w", padx=(0, 8))
        self.lines = []
        cells = []
        for i in range(ROWS):
            name, flour = tk.StringVar(), tk.BooleanVar()
            weight, pct = tk.StringVar(), tk.StringVar()
            e_name = ttk.Entry(grid, textvariable=name, width=24)
            e_name.grid(row=i + 1, column=0, sticky="w", pady=2, padx=(0, 8))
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
        self.cells = cells
        grid_keys(cells)
        self.flour_note = tk.Label(left, text="", bg=BG, fg=CHARCOAL, font=(f, 10),
                                   anchor="w", justify="left")
        self.flour_note.pack(anchor="w", pady=(4, 0))
        self._busy = False

        batch = tk.Frame(left, bg=BG)
        batch.pack(anchor="w", pady=(10, 0))
        self.flour_w, self.dough_w = tk.StringVar(), tk.StringVar()
        tk.Label(batch, text=title_case("Flour weight"), bg=BG, fg=CHARCOAL,
                 font=(f, 10)).pack(side="left")
        ttk.Entry(batch, textvariable=self.flour_w, width=10).pack(side="left", padx=(4, 12))
        tk.Label(batch, text="or " + title_case("Dough weight wanted"), bg=BG, fg=CHARCOAL,
                 font=(f, 10)).pack(side="left")
        ttk.Entry(batch, textvariable=self.dough_w, width=10).pack(side="left", padx=(4, 0))
        tk.Label(batch, text="  (same unit as the weights)", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(side="left")

        btns = tk.Frame(left, bg=BG)
        btns.pack(anchor="w", pady=(10, 0))
        ttk.Button(btns, text="Work Out %", command=self.work_pct).pack(side="left")
        ttk.Button(btns, text="Work Out Weights", command=self.work_weights).pack(
            side="left", padx=8)
        ttk.Button(btns, text="Load Example", command=self.load_example).pack(side="left")
        ttk.Button(btns, text="Clear", command=self.clear).pack(side="left", padx=8)

        self.total = tk.Label(left, text="", bg=BG, fg=CHARCOAL, font=(f, 12, "bold"),
                              anchor="w", justify="left")
        self.total.pack(fill="x", pady=(10, 0))
        self.steps = tk.Label(left, text="", bg=BG, fg=CHARCOAL, font=(f, 10), anchor="w",
                              justify="left", wraplength=560)
        self.steps.pack(fill="x", pady=(4, 0))
        self.error = tk.Label(left, text="", bg=BG, fg=LOW_FG, font=(f, 10), anchor="w",
                              justify="left", wraplength=560)
        self.error.pack(fill="x", pady=(4, 0))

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
        self.total.config(text="")
        self.steps.config(text="")
        self.error.config(text=str(e))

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
        self._show(f"Total {bakers.pct_text(total_pct)}%  ·  dough "
                   f"{units.fmt(round(dough, 1))} {u}", steps)

    def work_weights(self):
        try:
            rows = self._pick_flour(self._rows("pct"))
            fw = self._num(title_case("Flour weight"), self.flour_w.get())
            dw = self._num(title_case("Dough weight"), self.dough_w.get())
            done, flour, dough, steps = bakers.weights(rows, fw, dw)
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
        self._show(f"Flour {units.fmt(round(flour, 1))} {u}  ·  dough "
                   f"{units.fmt(round(dough, 1))} {u}", [s + "" for s in steps])

    def load_example(self):
        self.clear()
        self._busy = True
        for ln, (name, flour, w) in zip(self.lines, bakers.EXAMPLE):
            ln["name"].set(name)
            ln["flour"].set(flour)
            ln["weight"].set(units.fmt_input(w))
        self.unit.set("g")
        self._busy = False
        self.work_pct()

    def clear(self):
        self._busy = True
        for ln in self.lines:
            for k in ("name", "weight", "pct"):
                ln[k].set("")
            ln["flour"].set(False)
            ln["pct_entry"].configure(style="TEntry")
        self._busy = False
        self.flour_note.config(text="")
        self.flour_w.set("")
        self.dough_w.set("")
        self.total.config(text="")
        self.steps.config(text="")
        self.error.config(text="")
