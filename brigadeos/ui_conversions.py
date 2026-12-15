# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Conversion Quick Reference: Inventory > Tools > Conversion Quick Reference.

A read-only look-up sheet with tabs (Basics, Baking & Dry Goods, Herbs & Spices,
Fats & Oils, Dairy & Eggs, Starches & Grains) and a Search box that looks across every
tab. Every row shows where its number came from. It never changes costing or any saved data.
"""
import tkinter as tk
from tkinter import ttk

from . import conversions
from .ui_common import BG, CHARCOAL, STEEL, StripedTreeview, focus_list, row_menu, set_heading

f = conversions.fmt

# column key, heading, width, anchor
BASICS_COLS = [("group", "Kind", 120, "w"), ("item", "Item", 170, "w"),
               ("equals", "Equals", 440, "w"), ("source", "Source", 90, "w"),
               ("notes", "Notes", 150, "w")]
FOOD_COLS = [("item", "Item", 230, "w"), ("oz_cup", "Oz per Cup", 80, "e"),
             ("g_cup", "Grams per Cup", 95, "e"), ("cups_lb", "Cups per Lb", 85, "e"),
             ("source", "Source", 150, "w"), ("notes", "Notes", 300, "w")]
SPICE_COLS = [("item", "Item", 250, "w"), ("oz_cup", "Oz per Cup", 80, "e"),
              ("g_cup", "Grams per Cup", 95, "e"), ("tbsp_oz", "Tbsp per Oz", 85, "e"),
              ("oz_tbsp", "Oz per Tbsp", 85, "e"), ("each_oz", "Each per Oz", 85, "e"),
              ("source", "Source", 140, "w"), ("notes", "Notes", 150, "w")]
STARCH_COLS = [("item", "Item", 200, "w"), ("rawoz", "Raw Oz per Cup", 110, "e"),
               ("g_cup", "Raw Grams per Cup", 130, "e"), ("raw_cups_lb", "Raw Cups per Lb", 115, "e"),
               ("cooked_oz_cup", "Cooked Oz per Cup", 130, "e"),
               ("cooked_cups_per_raw_cup", "Cooked Cups from 1 Raw Cup", 180, "e"),
               ("cooked_cups_per_lb", "Cooked Cups from 1 Lb Raw", 170, "e"),
               ("cooked_lb_per_lb", "Lb Cooked from 1 Lb Raw", 160, "e"),
               ("source", "Source", 120, "w"), ("notes", "Notes", 150, "w")]
SEARCH_COLS = [("section", "Tab", 125, "w"), ("item", "Item", 210, "w"),
               ("detail", "What it tells you", 420, "w"), ("source", "Source", 200, "w")]

COLS = {"Basics": BASICS_COLS, "Baking & Dry Goods": FOOD_COLS, "Herbs & Spices": SPICE_COLS,
        "Fats & Oils": FOOD_COLS, "Dairy & Eggs": FOOD_COLS, "Starches & Grains": STARCH_COLS}

TAB_NOTES = {
    "Basics": "Weight, volume, US measures, length, temperature and fractions.",
    "Baking & Dry Goods": "Weights are approximate; for exact amounts, weigh it. "
                          "Grams = oz x 28.35.",
    "Herbs & Spices": "Tbsp per Oz = tablespoons in 1 oz. Each per Oz = how many whole "
                      "pieces (leaves, pods) are in 1 oz.",
    "Fats & Oils": "1 cup of any fat or oil here is 8 fl oz.",
    "Dairy & Eggs": "Cheese weights depend on how it is cut: shredded, diced or melted.",
    "Starches & Grains": "Raw to cooked. Use the formulas below to work out how much raw to buy.",
}

INTRO = ("A look-up sheet only: nothing here changes your recipes, costs or inventory. "
         "Type in Search to look across every tab. Source: Gisslen = Gisslen, Professional "
         "Baking. Book of Yields = The Book of Yields, 8th Edition. Average of both books = "
         "Gisslen and Book of Yields disagreed, so the average is shown. Derrek's sheet = "
         "your own sheets.")


def detail_text(r):
    """One plain line for the search results."""
    if r["section"] == "Basics" or r.get("equals"):
        return r["equals"]
    parts = []
    oz = r["oz_cup"] if r["oz_cup"] is not None else r["raw_oz_cup"]
    if oz is not None:
        label = "raw oz per cup" if r["raw_oz_cup"] is not None else "oz per cup"
        parts.append(f"{f(oz)} {label}")
        if r["g_cup"] is not None:
            parts.append(f"{r['g_cup']} g per cup")
    if r["cups_lb"] is not None:
        parts.append(f"{f(r['cups_lb'])} cups per lb")
    if r["raw_cups_lb"] is not None:
        parts.append(f"{f(r['raw_cups_lb'])} raw cups per lb")
    if r["tbsp_oz"] is not None:
        parts.append(f"{f(r['tbsp_oz'])} tbsp per oz")
    if r["each_oz"] is not None:
        parts.append(f"{f(r['each_oz'])} each per oz")
    if r["cooked_cups_per_lb"] is not None:
        parts.append(f"{f(r['cooked_cups_per_lb'])} cups cooked from 1 lb raw")
    if r["notes"]:
        parts.append(r["notes"])
    return "; ".join(parts)


def row_values(section, r):
    if section == "Basics":
        return (r["group"], r["item"], r["equals"], r["source"], r["notes"])
    if section == "Herbs & Spices":
        return (r["item"], f(r["oz_cup"]), "" if r["g_cup"] is None else str(r["g_cup"]),
                f(r["tbsp_oz"]), f(r["oz_tbsp"]), f(r["each_oz"]), r["source"], r["notes"])
    if section == "Starches & Grains":
        rawoz = r["raw_oz_cup"] if r["raw_oz_cup"] is not None else r["oz_cup"]
        cups = r["raw_cups_lb"] if r["raw_cups_lb"] is not None else r["cups_lb"]
        return (r["item"], f(rawoz), "" if r["g_cup"] is None else str(r["g_cup"]), f(cups),
                f(r["cooked_oz_cup"]), f(r["cooked_cups_per_raw_cup"]),
                f(r["cooked_cups_per_lb"]), f(r["cooked_lb_per_lb"]), r["source"], r["notes"])
    if r["oz_cup"] is None and r.get("equals"):
        # egg sizes and notes: the fact itself goes in the Notes column
        return (r["item"], "", "", "", r["source"],
                "; ".join(x for x in (r["equals"], r["notes"]) if x))
    return (r["item"], f(r["oz_cup"]), "" if r["g_cup"] is None else str(r["g_cup"]),
            f(r["cups_lb"]), r["source"], r["notes"])


class ConversionScreen(tk.Frame):
    title_text = "Conversion Quick Reference"

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        fam = app.family
        self.rows = conversions.load_rows()
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        from .ui import InventoryScreen
        ttk.Button(top, text="‹ Inventory",
                   command=lambda: app.show(InventoryScreen)).pack(side="left")
        tk.Label(top, text=self.title_text, font=(fam, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)

        srow = tk.Frame(self, bg=BG)
        srow.pack(fill="x", pady=(10, 0))
        tk.Label(srow, text="Search:", font=(fam, 11), fg=CHARCOAL, bg=BG).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(srow, textvariable=self.search_var, width=32)
        self.search_entry.pack(side="left", padx=(8, 8))
        ttk.Button(srow, text="Clear", command=self.clear_search).pack(side="left")
        self.count_lab = tk.Label(srow, text="Looks across every tab.", font=(fam, 10),
                                  fg=STEEL, bg=BG)
        self.count_lab.pack(side="left", padx=(10, 0))
        self.search_var.trace_add("write", lambda *a: self.apply_search())
        self.search_entry.bind("<Escape>", lambda e: self.clear_search())

        self.intro = tk.Label(self, text=INTRO, bg=BG, fg=STEEL, font=(fam, 10), wraplength=960,
                              justify="left", anchor="w")
        self.intro.pack(fill="x", pady=(6, 0))
        self.bind("<Configure>", lambda e: e.widget is self and self.intro.configure(
            wraplength=max(300, e.width - 50)), add="+")

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, pady=(8, 0))
        self.nb = ttk.Notebook(self.body)
        self.trees = {}
        for sec in conversions.SECTIONS:
            page = tk.Frame(self.nb, bg=BG)
            self.nb.add(page, text=sec)
            tk.Label(page, text=TAB_NOTES[sec], bg=BG, fg=STEEL, font=(fam, 10),
                     anchor="w").pack(fill="x", pady=(6, 4))
            if sec == "Starches & Grains":
                self.build_formulas(page)
            self.trees[sec] = self.make_tree(page, COLS[sec])
        self.nb.pack(fill="both", expand=True)

        # search results: one list from every tab, shown instead of the tabs
        self.results_page = tk.Frame(self.body, bg=BG)
        self.results_title = tk.Label(self.results_page, text="", bg=BG, fg=CHARCOAL,
                                      font=(fam, 11, "bold"), anchor="w")
        self.results_title.pack(fill="x", pady=(6, 4))
        self.results = self.make_tree(self.results_page, SEARCH_COLS)
        self.results.bind("<Double-1>", lambda e: self.show_in_tab())
        self.results.bind("<Return>", lambda e: self.show_in_tab())

        self.fill_tabs()
        self.after_idle(self.search_entry.focus_set)

    # -- building -----------------------------------------------------------------------
    def make_tree(self, page, cols):
        wrap = tk.Frame(page, bg=BG)
        wrap.pack(fill="both", expand=True)
        tree = StripedTreeview(wrap, columns=[c[0] for c in cols], show="headings",
                               selectmode="browse")
        for k, t, w, a in cols:
            set_heading(tree, k, t, w, a, stretch=True)
            # never squeeze a column narrower than its set width, so cell text is not cut;
            # a side-to-side scroll bar appears instead when the window is narrow
            tree.column(k, minwidth=tree.column(k, "width"))
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)

        def xset(first, last, hsb=hsb):
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()
            hsb.set(first, last)
        tree.configure(yscrollcommand=sb.set, xscrollcommand=xset)
        tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        # read-only: right-click only offers Copy of the row's text
        row_menu(tree, lambda iid, tree=tree: [("Copy Row", lambda: self.copy_row(tree, iid))]
                 if iid else [])
        return tree

    def build_formulas(self, page):
        fam = self.app.family
        box = tk.Frame(page, bg="#FFFFFF", highlightbackground="#D5D9DD", highlightthickness=1,
                       padx=10, pady=6)
        box.pack(side="bottom", fill="x", pady=(6, 0))
        tk.Label(box, text="How much raw do I need? (Book of Yields 8e formulas, in plain words)",
                 bg="#FFFFFF", fg=CHARCOAL, font=(fam, 10, "bold"), anchor="w").pack(fill="x")
        self.formula_labels = []
        for title, words, example in conversions.STARCH_FORMULAS:
            lab = tk.Label(box, text=f"{title}: {words}  {example}", bg="#FFFFFF", fg=CHARCOAL,
                           font=(fam, 9), anchor="w", justify="left", wraplength=940, pady=0)
            lab.pack(fill="x")
            self.formula_labels.append(lab)
        # wrap to the box width so no line runs off the right edge on a small screen
        box.bind("<Configure>", lambda e: [l.configure(wraplength=max(300, e.width - 30))
                                          for l in self.formula_labels])

    def copy_row(self, tree, iid):
        text = "  |  ".join(str(v) for v in tree.item(iid, "values") if str(v).strip())
        self.clipboard_clear()
        self.clipboard_append(text)

    # -- filling ------------------------------------------------------------------------
    def fill_tabs(self):
        for sec, tree in self.trees.items():
            tree.delete(*tree.get_children())
            n = 0
            for r in self.rows:
                if r["section"] == sec:
                    tree.insert("", "end", iid=f"{sec}|{n}", values=row_values(sec, r))
                    n += 1

    def apply_search(self):
        q = self.search_var.get().strip()
        if not q:
            self.results_page.pack_forget()
            self.nb.pack(fill="both", expand=True)
            self.count_lab.configure(text="Looks across every tab.")
            return
        hits = conversions.search(self.rows, q)
        self.nb.pack_forget()
        self.results_page.pack(fill="both", expand=True)
        self.results.delete(*self.results.get_children())
        self.hits = hits
        for i, r in enumerate(hits):
            name = r["item"] if not r["group"] or r["section"] == "Basics" else \
                f"{r['group']}: {r['item']}"
            self.results.insert("", "end", iid=str(i),
                                values=(r["section"], name, detail_text(r), r["source"]))
        word = "match" if len(hits) == 1 else "matches"
        self.results_title.configure(
            text=f"{len(hits)} {word} for \"{q}\" in every tab"
                 + ("   (double-click a row to see it on its tab)" if hits else
                    "   Try one word, like rice, butter or salt."))
        self.count_lab.configure(text=f"{len(hits)} {word}")

    def clear_search(self):
        self.search_var.set("")
        self.search_entry.focus_set()

    def show_in_tab(self):
        sel = self.results.selection()
        if not sel:
            return
        r = self.hits[int(sel[0])]
        sec = r["section"]
        same = [x for x in self.rows if x["section"] == sec]
        idx = same.index(r)
        self.search_var.set("")
        self.nb.select(conversions.SECTIONS.index(sec))
        tree = self.trees[sec]
        iid = f"{sec}|{idx}"
        if tree.exists(iid):
            tree.selection_set(iid)
            tree.see(iid)
            focus_list(tree)
