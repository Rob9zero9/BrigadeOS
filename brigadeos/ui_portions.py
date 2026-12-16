# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.19 Portion Calculator: Recipe Manager > Portion Calculator...

Tell it what you are serving; it tells you how much to make. It opens with the recipe that
was highlighted in Recipe Manager. Three ways to portion (Each, Pan cuts, Scoop or weight),
a plain answer, "Show me the math", and Save PDF... / Print. The PDF is the same scaled
recipe PDF Scale... makes (pdf.recipe_pdf with the batch factor), with the plan on top.
Cost is read live from the recipe's Cost Card. The saved recipe is never changed.
"""
import datetime
import os
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import pdf, portions, units
from .ui_common import BG, CHARCOAL, STEEL, release_grab, restore_grab

PANEL_BG = "#FFFFFF"
PANEL_EDGE = "#D5D9DD"
ANSWER_BG = "#E8F0E3"
ANSWER_EDGE = "#7FA36B"
WAIT_BG = "#F1F2F4"
MATH_BG = "#FBF8EA"
MATH_EDGE = "#E3D9A6"
NO_SCOOP = "(none)"


class ScrollPanel(tk.Frame):
    """A white panel whose inside scrolls up and down when it is taller than the window."""
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL_BG, highlightbackground=PANEL_EDGE,
                         highlightcolor=PANEL_EDGE, highlightthickness=1)
        self.canvas = tk.Canvas(self, bg=PANEL_BG, highlightthickness=0, bd=0)
        self.canvas.configure(takefocus=0)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=PANEL_BG, padx=16, pady=12)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self._yset)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self._win, width=e.width))
        for w in (self.canvas, self.inner):
            w.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"), add="+")
            w.bind("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"), add="+")
            w.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(
                -1 if e.delta > 0 else 1, "units"), add="+")

    def _yset(self, first, last):
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.sb.pack_forget()
        elif not self.sb.winfo_ismapped():
            self.sb.pack(side="right", fill="y", before=self.canvas)
        self.sb.set(first, last)


class PortionCalculatorScreen(tk.Frame):
    title_text = "Portion Calculator"

    def __init__(self, parent, app, recipe_id=None):
        super().__init__(parent, bg=BG, padx=20, pady=12)
        self.app, self.db = app, app.db
        fam = app.family
        self.fam = fam
        self.result = None
        self.facts = None
        self.math_open = False
        self._wrap_labels = []
        st = ttk.Style(self)
        st.configure("Dark.TButton", background=CHARCOAL, foreground="#FFFFFF",
                     font=(fam, 11, "bold"), padding=(12, 6))
        st.map("Dark.TButton", background=[("active", "#44484F")],
               foreground=[("active", "#FFFFFF")])

        # recipes (every Recipe Manager recipe), by name
        self.recipes = sorted(self.db.list_recipes(), key=lambda r: r["name"].lower())
        self.recipe_labels, seen = [], {}
        for r in self.recipes:
            lab = r["name"]
            seen[lab] = seen.get(lab, 0) + 1
            if seen[lab] > 1:
                lab = f"{lab} ({seen[lab]})"
            self.recipe_labels.append(lab)
        self.pans = portions.hotel_pans()
        self.pan_labels = [portions.pan_label(p) for p in self.pans]
        self.scoops = portions.scoops()
        self.scoop_labels = [NO_SCOOP] + [portions.scoop_label(s) for s in self.scoops]
        us = self.db.display_system() == "U.S."

        # -- top bar ----------------------------------------------------------------------
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Recipe Manager", command=self.back).pack(side="left")
        self.cost_btn = ttk.Button(top, text="Cost Card ›", command=lambda: self.jump("cost"))
        self.cost_btn.pack(side="right")
        self.recipe_btn = ttk.Button(top, text="Recipe ›", command=lambda: self.jump("recipe"))
        self.recipe_btn.pack(side="right", padx=(0, 8))
        tk.Label(self, text=self.title_text, font=(fam, 20, "bold"), fg=CHARCOAL, bg=BG,
                 anchor="w").pack(fill="x", pady=(8, 0))
        tk.Label(self, text="Tell it what you are serving. It tells you how much to make.",
                 font=(fam, 10), fg=STEEL, bg=BG, anchor="w").pack(fill="x")

        # -- bottom bar (packed before the body so it always shows) ------------------------
        bar = tk.Frame(self, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(8, 0))
        self.pdf_btn = ttk.Button(bar, text="Save PDF…", style="Dark.TButton",
                                  command=self.save_pdf)
        self.pdf_btn.pack(side="left")
        self.print_btn = ttk.Button(bar, text="Print", command=self.print_plan)
        self.print_btn.pack(side="left", padx=(8, 12))
        tk.Label(bar, text="PDF shows the date it was made, so you know which prices it used.\n"
                           "PDF plan: guests, pans, batches, cost, and the scaled recipe. Your "
                           "saved recipe is not changed.",
                 font=(fam, 9), fg=STEEL, bg=BG, justify="left").pack(side="left")
        self.status = tk.Label(self, text="", font=(fam, 9), fg=STEEL, bg=BG, anchor="w")
        self.status.pack(side="bottom", fill="x")

        # -- body: questions on the left, answer on the right ------------------------------
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, pady=(10, 0))
        body.grid_columnconfigure(0, weight=1, uniform="half")
        body.grid_columnconfigure(1, weight=1, uniform="half")
        body.grid_rowconfigure(0, weight=1)
        self.left = ScrollPanel(body)
        self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.right = ScrollPanel(body)
        self.right.grid(row=0, column=1, sticky="nsew")
        L = self.left.inner

        self.guests_var = tk.StringVar(value="")
        self.recipe_var = tk.StringVar()
        self.mode_var = tk.StringVar(value=portions.MODE_LABELS[portions.EACH])
        self.pan_var = tk.StringVar()
        self.cuts_var = tk.StringVar()
        self.served_var = tk.StringVar()
        self.served_unit = tk.StringVar(value="oz" if us else "g")
        self.net_var = tk.StringVar()
        self.net_unit = tk.StringVar(value="lb" if us else "kg")
        self.scoop_var = tk.StringVar(value=NO_SCOOP)

        self.question(L, "1.  How many guests?")
        self.guests_entry = ttk.Entry(L, textvariable=self.guests_var, width=10)
        self.guests_entry.pack(anchor="w", pady=(2, 8))
        self.question(L, "2.  Which recipe?")
        self.recipe_cb = ttk.Combobox(L, textvariable=self.recipe_var, values=self.recipe_labels,
                                      state="readonly", width=38,
                                      height=min(20, max(1, len(self.recipe_labels))))
        self.recipe_cb.pack(anchor="w", pady=(2, 0))
        self.recipe_hint = self.hint(L, "")
        self.question(L, "3.  How do you portion it?")
        self.mode_cb = ttk.Combobox(L, textvariable=self.mode_var, state="readonly", width=38,
                                    values=[portions.MODE_LABELS[m] for m in portions.MODES])
        self.mode_cb.pack(anchor="w", pady=(2, 8))
        ttk.Separator(L, orient="horizontal").pack(fill="x", pady=(2, 8))
        self.mode_box = tk.Frame(L, bg=PANEL_BG)
        self.mode_box.pack(fill="x")

        # -- answer side ---------------------------------------------------------------------
        R = self.right.inner
        tk.Label(R, text="Answer", font=(fam, 12, "bold"), fg=CHARCOAL, bg=PANEL_BG,
                 anchor="w").pack(fill="x")
        self.answer = tk.Frame(R, bg=ANSWER_BG, highlightbackground=ANSWER_EDGE,
                               highlightthickness=1, padx=12, pady=8)
        self.answer.pack(fill="x", pady=(6, 4))
        self.hint(R, "Cost comes from the recipe's Cost Card and updates when AP prices change.")
        self.math_btn = ttk.Button(R, text="Show Me the Math ▸", command=self.toggle_math)
        self.math_btn.pack(anchor="w", pady=(8, 2))
        self.math_hint = self.hint(R, "Hidden until you click it.")
        self.math_box = tk.Frame(R, bg=MATH_BG, highlightbackground=MATH_EDGE,
                                 highlightthickness=1, padx=12, pady=8)

        if recipe_id is not None:
            for r, lab in zip(self.recipes, self.recipe_labels):
                if r["id"] == recipe_id:
                    self.recipe_var.set(lab)
        if not self.recipe_var.get() and self.recipe_labels:
            self.recipe_var.set(self.recipe_labels[0])
        if self.pans:
            start = "Full medium" if any(p["item"] == "Full medium" for p in self.pans) else \
                self.pans[0]["item"]
            self.pan_var.set(next(portions.pan_label(p) for p in self.pans if p["item"] == start))
            self.cuts_var.set(str(portions.default_cuts(self.pan()) or ""))

        for v in (self.guests_var, self.cuts_var, self.served_var, self.served_unit,
                  self.net_var, self.net_unit, self.scoop_var):
            v.trace_add("write", lambda *a: self.recalc())
        self.recipe_var.trace_add("write", lambda *a: self.on_recipe())
        self.mode_var.trace_add("write", lambda *a: self.build_mode())
        self.pan_var.trace_add("write", lambda *a: self.on_pan())
        self.left.canvas.bind("<Configure>", self._rewrap, add="+")
        self.right.canvas.bind("<Configure>", self._rewrap, add="+")
        self.on_recipe(recalc=False)
        self.build_mode()
        self.after_idle(self.guests_entry.focus_set)

    # -- small builders ---------------------------------------------------------------------
    def question(self, parent, text):
        tk.Label(parent, text=text, font=(self.fam, 12, "bold"), fg=CHARCOAL, bg=PANEL_BG,
                 anchor="w").pack(fill="x", pady=(4, 0))

    def hint(self, parent, text, bg=PANEL_BG):
        lab = tk.Label(parent, text=text, font=(self.fam, 9), fg=STEEL, bg=bg, anchor="w",
                       justify="left", wraplength=400)
        lab.pack(fill="x", pady=(1, 6))
        self._wrap_labels.append(lab)
        return lab

    def weight_row(self, parent, var, unit_var):
        row = tk.Frame(parent, bg=PANEL_BG)
        row.pack(anchor="w", pady=(2, 0))
        e = ttk.Entry(row, textvariable=var, width=9)
        e.pack(side="left")
        ttk.Combobox(row, textvariable=unit_var, values=list(units.WEIGHT_UNITS),
                     state="readonly", width=5).pack(side="left", padx=(8, 0))
        return e

    def _rewrap(self, event=None):
        """Hints wrap to their own panel's width (left questions or right answer side)."""
        widths = {}
        for panel in (self.left, self.right):
            widths[str(panel.inner)] = max(240, panel.canvas.winfo_width() - 40)
        for lab in self._wrap_labels:
            if not lab.winfo_exists():
                continue
            w = next((v for k, v in widths.items() if str(lab).startswith(k)), None)
            if w:
                lab.configure(wraplength=w)

    # -- picks ---------------------------------------------------------------------------------
    def mode(self):
        lab = self.mode_var.get()
        for m in portions.MODES:
            if portions.MODE_LABELS[m] == lab:
                return m
        return portions.EACH

    def recipe_id(self):
        lab = self.recipe_var.get()
        if lab in self.recipe_labels:
            return self.recipes[self.recipe_labels.index(lab)]["id"]
        return None

    def pan(self):
        lab = self.pan_var.get()
        return self.pans[self.pan_labels.index(lab)] if lab in self.pan_labels else None

    def scoop(self):
        lab = self.scoop_var.get()
        if lab in self.scoop_labels[1:]:
            return self.scoops[self.scoop_labels.index(lab) - 1]
        return None

    def on_recipe(self, recalc=True):
        rid = self.recipe_id()
        self.facts = portions.recipe_facts(self.db, rid) if rid else None
        self.recipe_hint.configure(text=portions.batch_hint(self.facts) if self.facts else
                                   "No recipes yet. Make one in Recipe Manager first.")
        state = "normal" if rid else "disabled"
        self.recipe_btn.configure(state=state)
        self.cost_btn.configure(state=state)
        if recalc:
            self.recalc()

    def on_pan(self):
        p = self.pan()
        cuts = portions.default_cuts(p)
        self.cuts_var.set(str(cuts) if cuts else "")      # other pans: the cook types the cuts
        if getattr(self, "pan_hint", None) is not None and self.pan_hint.winfo_exists():
            self.pan_hint.configure(text=self.pan_hold_text())
        self.recalc()

    def pan_hold_text(self):
        p = self.pan()
        return (f"Holds {p['nonspill_qt']} qt without spilling (Book of Yields 8e)." if p
                else "")

    # -- the part under question 3 changes with the portion mode ---------------------------------
    def build_mode(self):
        for w in self.mode_box.winfo_children():
            w.destroy()
        self._wrap_labels = [l for l in self._wrap_labels if l.winfo_exists()]
        self.pan_hint = None
        B = self.mode_box
        m = self.mode()
        if m == portions.EACH:
            self.hint(B, portions.MODE_HINTS[portions.EACH])
        else:
            self.question(B, "4.  Which pan?")
            self.pan_cb = ttk.Combobox(B, textvariable=self.pan_var, values=self.pan_labels,
                                       state="readonly", width=30, height=min(25, len(self.pan_labels)))
            self.pan_cb.pack(anchor="w", pady=(2, 0))
            if m == portions.PAN:
                self.hint(B, "")
                self.question(B, "5.  Cuts per pan")
                self.cuts_entry = ttk.Entry(B, textvariable=self.cuts_var, width=8)
                self.cuts_entry.pack(anchor="w", pady=(2, 0))
                self.hint(B, portions.CUTS_NOTE + " Depth changes the size of each piece, not "
                             "how many pieces you cut.")
                self.question(B, "6.  How much is one piece on the plate?")
                self.served_entry = self.weight_row(B, self.served_var, self.served_unit)
                self.hint(B, "This is EP: what goes on the plate. The calculator works back "
                             "from it to how many batches to make. Leave it blank to count "
                             "batches by portions.")
            else:
                self.pan_hint = self.hint(B, self.pan_hold_text())
                self.question(B, "5.  Which scoop? (optional)")
                ttk.Combobox(B, textvariable=self.scoop_var, values=self.scoop_labels,
                             state="readonly", width=30,
                             height=len(self.scoop_labels)).pack(anchor="w", pady=(2, 0))
                self.hint(B, "Scoops measure volume, not weight. Weigh one served scoop to get "
                             "the portion weight.")
                self.question(B, "6.  Weight of one served portion")
                self.served_entry = self.weight_row(B, self.served_var, self.served_unit)
                self.hint(B, "This is EP: what goes on the plate.")
                self.question(B, "7.  Net food weight in one pan")
                self.net_entry = self.weight_row(B, self.net_var, self.net_unit)
                self.hint(B, "Weigh the filled pan, then subtract the empty pan weight.")
        self._rewrap()
        self.left.canvas.yview_moveto(0)
        self.recalc()

    # -- the answer ---------------------------------------------------------------------------
    def compute(self):
        if self.recipe_id():
            self.facts = portions.recipe_facts(self.db, self.recipe_id())   # live prices
        return portions.plan(self.facts, self.guests_var.get(), self.mode(), pan=self.pan(),
                             cuts=self.cuts_var.get(), served=self.served_var.get(),
                             served_unit=self.served_unit.get(), net=self.net_var.get(),
                             net_unit=self.net_unit.get(), scoop=self.scoop(),
                             cur=self.db.currency() or "$")

    def recalc(self):
        if not hasattr(self, "answer"):
            return
        for w in self.answer.winfo_children():
            w.destroy()
        try:
            res = self.compute()
        except portions.PlanError as e:
            self.result = None
            self.answer.configure(bg=WAIT_BG, highlightbackground=PANEL_EDGE)
            self.line(self.answer, str(e), 11, False, WAIT_BG, STEEL)
            self.fill_math()
            self.pdf_btn.state(["disabled"])
            self.print_btn.state(["disabled"])
            return
        self.result = res
        self.answer.configure(bg=ANSWER_BG, highlightbackground=ANSWER_EDGE)
        for t in res["headline"]:
            self.line(self.answer, t, 16, True)
        for t in res["explain"]:
            self.line(self.answer, t, 10, False)
        if res["fit"]:
            self.line(self.answer, res["fit"], 10, False)
        self.line(self.answer, res["cost_line"], 12, True, pad=(6, 0))
        self.line(self.answer, res["per_guest_line"], 12, True)
        for t in res["notes"]:
            self.line(self.answer, t, 9, False, fg=STEEL)
        self.fill_math()
        self.pdf_btn.state(["!disabled"])
        self.print_btn.state(["!disabled"])

    def line(self, parent, text, size, bold, bg=None, fg=CHARCOAL, pad=(0, 2)):
        bg = bg or parent.cget("bg")
        lab = tk.Label(parent, text=text, font=(self.fam, size, "bold" if bold else "normal"),
                       fg=fg, bg=bg, anchor="w", justify="left")
        lab.pack(fill="x", pady=pad)
        width = max(240, self.right.winfo_width() - 70)
        lab.configure(wraplength=width)
        parent.bind("<Configure>", lambda e, p=parent: [
            c.configure(wraplength=max(200, e.width - 28)) for c in p.winfo_children()
            if isinstance(c, tk.Label)], add="")
        return lab

    def toggle_math(self):
        self.math_open = not self.math_open
        if self.math_open:
            self.math_btn.configure(text="Hide the Math ▾")
            self.math_hint.pack_forget()
            self.math_box.pack(fill="x", pady=(4, 0))
        else:
            self.math_btn.configure(text="Show Me the Math ▸")
            self.math_box.pack_forget()
            self.math_hint.pack(fill="x", pady=(1, 6))
        self.fill_math()

    def fill_math(self):
        for w in self.math_box.winfo_children():
            w.destroy()
        if not self.math_open:
            return
        if self.result is None:
            self.line(self.math_box, "Fill in the questions on the left to see the math.", 10,
                      False, fg=STEEL)
            return
        for title, lines in self.result["steps"]:
            self.line(self.math_box, title, 10, True, pad=(4, 0))
            for t in lines:
                self.line(self.math_box, t, 10, False)

    # -- moving around ------------------------------------------------------------------------
    def back(self):
        from .ui_recipes import RecipeListScreen
        self.app.show(RecipeListScreen, "recipe")

    def jump(self, view):
        rid = self.recipe_id()
        if rid:
            from .ui_recipes import DishScreen
            self.app.show(DishScreen, rid, view)

    # -- PDF (the Scale… recipe PDF with the plan on top) --------------------------------------
    def default_name(self, day=None):
        day = day or datetime.date.today()
        r = self.facts["name"] if self.facts else "Recipe"
        safe = "".join(ch for ch in r if ch not in '\\/:*?"<>|').strip()
        g = self.result["guests"] if self.result else ""
        return f"{safe} - Portion Plan {g} guests {day.isoformat()}.pdf"

    def write_pdf(self, path, day=None):
        res = self.result or self.compute()
        plan = portions.pdf_plan_lines(self.facts, res, self.mode(), self.pan(), self.scoop(),
                                       day=day)
        pdf.recipe_pdf(self.db, self.facts["id"], path, self.db.display_system(),
                       res["factor"], plan=plan)

    def save_pdf(self):
        if self.result is None:
            return
        downloads = Path.home() / "Downloads"
        held = release_grab(self)
        try:
            path = filedialog.asksaveasfilename(
                parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=self.default_name())
        finally:
            restore_grab(held)
        if not path:
            return
        try:
            self.write_pdf(path)
        except OSError as e:
            messagebox.showerror("Save PDF", "Could not save the PDF there "
                                 f"({e.strerror or 'the file cannot be written'}). "
                                 "Pick another folder.", parent=self)
            return
        except Exception:
            messagebox.showerror("Save PDF", "Sorry, BrigadeOS could not write that PDF. "
                                 "The saved recipe is unchanged. Try again, or pick another "
                                 "folder.", parent=self)
            return
        self.status.configure(text=f"Saved {path}")

    def print_plan(self):
        if self.result is None:
            return
        from .ui_recipes import open_file
        path = os.path.join(tempfile.gettempdir(), self.default_name())
        try:
            self.write_pdf(path)
            open_file(path)          # opens in the PDF viewer, where you press Print
        except OSError as e:
            messagebox.showerror("Print", "Could not open the page to print "
                                 f"({e.strerror or 'no PDF viewer found'}). Use Save PDF… "
                                 "and open the file yourself.", parent=self)
