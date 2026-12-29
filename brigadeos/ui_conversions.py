# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Conversion Quick Reference: Inventory > Tools > Conversion Quick Reference.

A read-only look-up sheet with tabs (Basics, Baking & Dry Goods, Herbs & Spices,
Fats & Oils, Dairy & Eggs, Starches & Grains, Pans & Scoops, Meat Cuts) and a Search box that looks across every
tab. Every row shows where its number came from. It never changes costing or any saved data.
"""
import tkinter as tk
import tkinter.font as tkfont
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
STARCH_COLS = [("item", "Item", 200, "w"),
               ("rawoz", "Raw\nOz per Cup", 110, "e"),
               ("g_cup", "Raw\nGrams per Cup", 130, "e"),
               ("raw_cups_lb", "Raw\nCups per Lb", 115, "e"),
               ("cooked_oz_cup", "Cooked\nOz per Cup", 130, "e"),
               ("cooked_cups_per_raw_cup", "Cooked Cups\nfrom 1 Raw Cup", 180, "e"),
               ("cooked_cups_per_lb", "Cooked Cups\nfrom 1 Lb Raw", 170, "e"),
               ("cooked_lb_per_lb", "Lb Cooked\nfrom 1 Lb Raw", 160, "e"),
               ("source", "Source", 120, "w"), ("notes", "Notes", 150, "w")]
# Pans & Scoops: one table per section, picked with the "Show:" buttons.
HOTEL_COLS = [("item", "Pan", 150, "w"), ("size_in", "Size W x L x D\n(inches)", 120, "center"),
              ("brim_qt", "Brimful\nQuarts", 75, "e"), ("brim_l", "Brimful\nLiters", 75, "e"),
              ("nonspill_qt", "Nonspill\nQuarts", 80, "e"),
              ("nonspill_l", "Nonspill\nLiters", 80, "e"),
              ("source", "Source", 140, "w"), ("notes", "Notes", 220, "w")]
SHEET_COLS = [("size_in", "Piece Size\n(inches)", 90, "center"),
              ("size_cm", "Piece Size\n(cm)", 90, "center"),
              ("cuts", "Cuts\n(Width x Length)", 110, "center"),
              ("area_sqin", "Piece Area\n(sq in)", 90, "e"),
              ("area_sqcm", "Piece Area\n(sq cm)", 90, "e"),
              ("pieces", "Number of\nPieces", 90, "e"),
              ("source", "Source", 140, "w"), ("notes", "Notes", 260, "w")]
SCOOP_COLS = [("item", "Scoop (Disher)\nNumber", 110, "center"),
              ("fl_oz", "US fl oz", 80, "e"), ("ml", "mL", 80, "e"),
              ("cups_per_scoop", "Cups per\nScoop", 90, "e"),
              ("scoops_per_cup", "Scoops per\nCup", 90, "e"),
              ("source", "Source", 140, "w"), ("notes", "Notes", 200, "w")]
PAN_COLS = {"Hotel Pans": HOTEL_COLS, "Sheet Trays": SHEET_COLS, "Scoops": SCOOP_COLS}
# Meat Cuts (0.3.19): one table per species, picked with the "Show:" buttons. The A to E
# weight columns only have numbers for Lamb, so Beef and Pork hide them on their own.
MEAT_COLS = [("cut_section", "Section", 200, "w"), ("item", "NAMP #", 70, "center"),
             ("cut_name", "Product Name", 320, "w")] + \
            [(k, k[-1].upper() + "\n(lb)", 75, "center") for k in conversions.MEAT_WEIGHT_KEYS]
# Poultry (0.3.26): Section, Item # (the P-code), USDA #, Product Name.
# Beef, Pork and Lamb keep NAMP # and do not get a USDA column.
POULTRY_COLS = [("cut_section", "Section", 200, "w"), ("item", "Item #", 70, "center"),
                ("usda", "USDA #", 75, "center"), ("cut_name", "Product Name", 320, "w")]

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
         "Gisslen and Book of Yields disagreed, so the average is shown. Developer's sheet = "
         "your own sheets. IMPS = the meat item numbers purveyors use (Meat Buyer's Guide).")

# Columns that hold words, not numbers: they may be narrowed when the window is small,
# because the full row (with its whole note) is shown in the panel under the table.
TEXT_COLS = {"item", "source", "notes", "equals", "detail", "group", "size_in",
             "cut_section", "cut_name"}
# The column that takes any spare width, so long notes and details get the room.
# Meat Cuts: Section narrows first when the window is small, Product Name gets spare room.
WIDE_COL = {"notes", "equals", "detail", "cut_section", "cut_name"}
# Starches & Grains has the most columns. On a narrow window its headings use three
# short lines with the same meaning; wider windows keep the original two-line headings.
STARCH_COMPACT = {
    "rawoz": "Raw\nOz per\nCup",
    "g_cup": "Raw\nGrams\nper Cup",
    "raw_cups_lb": "Raw\nCups\nper Lb",
    "cooked_oz_cup": "Cooked\nOz per\nCup",
    "cooked_cups_per_raw_cup": "Cooked\nCups from\n1 Raw Cup",
    "cooked_cups_per_lb": "Cooked\nCups from\n1 Lb Raw",
    "cooked_lb_per_lb": "Lb Cooked\nfrom\n1 Lb Raw",
}
CELL_PAD = 12         # space left and right of the text in a cell
HEAD_PAD = 10


def heading_lines(title):
    from .labels import title_case
    return "\n".join(title_case(line) for line in title.split("\n"))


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


def pan_detail_text(r):
    """One plain line for a Pans & Scoops row in the search results."""
    if r["section"] == "Hotel Pans":
        parts = [f"{r['size_in']} in",
                 f"brimful {r['brim_qt']} qt ({r['brim_l']} L)",
                 f"nonspill {r['nonspill_qt']} qt ({r['nonspill_l']} L)"]
    elif r["section"] == "Sheet Trays":
        parts = [f"{r['size_cm']} cm", f"cuts {r['cuts']}",
                 f"{r['area_sqin']} sq in ({r['area_sqcm']} sq cm) each",
                 f"{r['pieces']} pieces per full sheet"]
    else:
        parts = [f"{r['fl_oz']} fl oz ({r['ml']} mL)", f"{r['cups_per_scoop']} cups per scoop",
                 f"{r['scoops_per_cup']} scoops per cup"]
    if r["notes"]:
        parts.append(r["notes"])
    return "; ".join(parts)


def meat_detail_text(r):
    """One plain line for a Meat Cuts row in the search results."""
    parts = [r["section"]]
    w = conversions.meat_weights(r)
    if w:
        parts.append(f"weight ranges (lb): {w}")
    if r.get("notes"):
        parts.append(r["notes"])
    return "; ".join(parts)


def meat_row_values(r):
    """A Meat Cuts row for its table, in MEAT_COLS order."""
    return (r["section"], r["item"], r["name"]) + tuple(
        r.get(k, "") for k in conversions.MEAT_WEIGHT_KEYS)


def poultry_row_values(r):
    """A Poultry row for its table, in POULTRY_COLS order."""
    return (r["section"], r["item"], r.get("usda", ""), r["name"])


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
        # 0.3.19: the cook's own notes pad, top right (the tables stay read-only)
        self.notes_button = ttk.Button(top, text="Chef's Notes…", command=self.open_notes)
        self.notes_button.pack(side="right")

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
        self.tables = {}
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

        self.build_pans_tab()
        self.build_meat_tab()

        self.body.bind("<Configure>", self.fit_tabs, add="+")
        self.fill_tabs()
        self.after_idle(self.fit_all)
        self.after_idle(self.search_entry.focus_set)

    def fit_tabs(self, event=None):
        """Keep every conversion tab's full name readable. Narrow windows get tighter
        side padding; windows with room use the normal notebook style."""
        width = self.body.winfo_width()
        if width <= 1:
            return
        labels = [str(self.nb.tab(t, "text")) for t in self.nb.tabs()]
        if not labels:
            return
        fam = self.app.family
        choice = (9, 2)
        if not hasattr(self, "_tab_fonts"):
            self._tab_fonts = {n: tkfont.Font(root=self, font=(fam, n)) for n in (11, 10, 9)}
        for size, smallest in ((11, 3), (10, 3), (10, 2), (9, 2)):
            text_w = sum(self._tab_fonts[size].measure(t) for t in labels)
            # Tab borders and focus take about 6 px per tab, plus a little for the
            # selected tab and the outside edges.
            spare = width - text_w - 6 * len(labels) - 12
            pad = min(16, spare // (2 * len(labels)))
            if pad >= smallest:
                choice = (size, pad)
                break
        style = ttk.Style(self)
        if choice == (11, 16):
            name = "TNotebook"
        else:
            size, pad = choice
            name = "Conversions.TNotebook"
            key = (fam, size, pad)
            if getattr(self, "_tab_style_key", None) != key:
                style.configure(name + ".Tab", font=(fam, size), padding=(pad, 7))
                self._tab_style_key = key
        if (self.nb.cget("style") or "TNotebook") != name:
            self.nb.configure(style=name)

    def open_notes(self):
        from .ui_chef_notes import open_chef_notes
        return open_chef_notes(self.app)

    # -- building -----------------------------------------------------------------------
    def make_tree(self, page, cols):
        fam = self.app.family
        wrap = tk.Frame(page, bg=BG)
        wrap.pack(fill="both", expand=True)
        # Our own header row (instead of the built-in one) so a long heading can use two
        # short lines, which keeps the Starches & Grains columns narrow enough to fit.
        head = tk.Frame(wrap, bg="#E1E4E8")
        tree = StripedTreeview(wrap, columns=[c[0] for c in cols], show="",
                               selectmode="browse")
        labels = {}
        for k, t, w, a in cols:
            tree.heading(k, text=heading_lines(t).replace("\n", " "))
            tree.column(k, width=w, minwidth=20, anchor=a, stretch=False)
            lab = tk.Label(head, text=heading_lines(t), bg="#E1E4E8", fg=CHARCOAL,
                           font=(fam, 10, "bold"), justify="center", bd=0,
                           highlightthickness=1, highlightbackground="#C9CED3")
            labels[k] = lab
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)

        def xset(first, last, hsb=hsb, tree=tree):
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()
            hsb.set(first, last)
            self.place_headers(tree)
        tree.configure(yscrollcommand=sb.set, xscrollcommand=xset)
        head.grid(row=0, column=0, sticky="ew")
        tree.grid(row=1, column=0, sticky="nsew")
        sb.grid(row=1, column=1, sticky="ns")
        # the header row also covers the corner above the scroll bar
        tk.Frame(wrap, bg="#E1E4E8").grid(row=0, column=1, sticky="nsew")
        hsb.grid(row=2, column=0, sticky="ew")
        wrap.grid_rowconfigure(1, weight=1)
        wrap.grid_columnconfigure(0, weight=1)

        # the whole selected row, wrapped, so a long note is never cut off or guessed at
        detail = tk.Label(wrap, text=self.DETAIL_HINT, bg="#FFFFFF", fg=STEEL,
                          font=(fam, 10), anchor="w", justify="left", padx=8, pady=5,
                          highlightthickness=1, highlightbackground="#D5D9DD")
        detail.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        detail.bind("<Configure>", lambda e, d=detail: d.configure(
            wraplength=max(200, e.width - 20)))

        self.tables[str(tree)] = {"tree": tree, "cols": cols, "labels": labels, "head": head,
                                  "detail": detail}
        tree.bind("<Configure>", lambda e, tree=tree: self.fit_columns(tree), add="+")
        tree.bind("<<TreeviewSelect>>", lambda e, tree=tree: self.show_detail(tree), add="+")
        # read-only: right-click only offers Copy of the row's text
        row_menu(tree, lambda iid, tree=tree: [("Copy Row", lambda: self.copy_row(tree, iid))]
                 if iid else [])
        return tree

    DETAIL_HINT = "Click a row to see the whole row here, with its full note."

    # -- fitting the columns to the window ---------------------------------------------
    def fonts(self):
        if not hasattr(self, "_cell_font"):
            fam = self.app.family
            self._cell_font = tkfont.Font(root=self, font=(fam, 11))
            self._head_font = tkfont.Font(root=self, font=(fam, 10, "bold"))
        return self._cell_font, self._head_font

    def fit_columns(self, tree):
        """Size each column to its content, hide columns this tab never fills, give spare
        width to the notes, and narrow word columns only if the window is too small."""
        info = self.tables.get(str(tree))
        if info is None:
            return
        avail = tree.winfo_width() - 6      # a few px of slack, or Tk shows a side scroll bar
        if avail <= 1:
            return
        cell_font, head_font = self.fonts()
        cols = info["cols"]
        kids = tree.get_children()
        shown, natural, floor = [], {}, {}
        text_widths = {}
        for i, (k, t, w, a) in enumerate(cols):
            values = [str(tree.set(iid, k)) for iid in kids]
            if kids and k != "item" and not any(v.strip() for v in values):
                continue                                   # empty on every row: hide it
            shown.append(k)
            if cols is STARCH_COLS:
                lines = heading_lines(t).split("\n")
            else:
                lines = info["labels"][k].cget("text").split("\n")
            head_w = max(head_font.measure(x) for x in lines) + HEAD_PAD
            text_w = max([cell_font.measure(v) for v in values if v.strip()] or [0]) + CELL_PAD
            text_widths[k] = text_w
            floor[k] = head_w
            natural[k] = max(head_w, text_w)
        if not shown:
            return
        if cols is STARCH_COLS:
            minimum = 0
            for k in shown:
                if k in WIDE_COL:
                    minimum += floor[k]
                elif k in TEXT_COLS:
                    minimum += max(floor[k], min(natural[k], 120))
                else:
                    minimum += natural[k]
            compact = minimum > avail
            for k, t, w, a in cols:
                if k not in shown:
                    continue
                use_compact = compact and k in STARCH_COMPACT
                # Compact lines are already in Title Case; keep "per" and "from" lower case.
                text = STARCH_COMPACT[k] if use_compact else heading_lines(t)
                lab = info["labels"][k]
                if lab.cget("text") != text:
                    lab.configure(text=text)
                if use_compact:
                    floor[k] = max(head_font.measure(x) for x in text.split("\n")) + HEAD_PAD
                    natural[k] = max(floor[k], text_widths[k])
        tree.configure(displaycolumns=shown)
        widths = dict(natural)
        total = sum(widths.values())
        wide = [k for k in shown if k in WIDE_COL]
        if total < avail and wide:
            widths[wide[-1]] += avail - total
        elif total > avail:
            # 1) narrow the notes/detail column, 2) then other word columns, never below
            # the heading width
            over = total - avail
            order = wide + [k for k in shown if k in TEXT_COLS and k not in WIDE_COL]
            for k in order:
                if over <= 0:
                    break
                low = floor[k] if k in wide else max(floor[k], min(natural[k], 120))
                give = min(over, max(0, widths[k] - low))
                widths[k] -= give
                over -= give
        for k in shown:
            tree.column(k, width=int(widths[k]))
        info["shown"] = shown
        self.place_headers(tree)

    def place_headers(self, tree):
        info = self.tables.get(str(tree))
        if info is None:
            return
        shown = info.get("shown") or [c[0] for c in info["cols"]]
        head = info["head"]
        lines = max(len(info["labels"][k].cget("text").split("\n")) for k in shown)
        _, head_font = self.fonts()
        height = lines * head_font.metrics("linespace") + 10
        head.configure(height=height)
        try:
            first = float(tree.xview()[0])
        except Exception:
            first = 0.0
        total = sum(int(tree.column(k, "width")) for k in shown)
        x = -int(round(first * total))
        for k, lab in info["labels"].items():
            if k not in shown:
                lab.place_forget()
        for k in shown:
            w = int(tree.column(k, "width"))
            info["labels"][k].place(x=x, y=0, width=w, height=height)
            x += w

    def fit_all(self):
        for info in self.tables.values():
            self.fit_columns(info["tree"])

    # -- the full row under the table ---------------------------------------------------
    def row_lines(self, tree, iid):
        info = self.tables[str(tree)]
        parts = []
        for k, t, w, a in info["cols"]:
            v = str(tree.set(iid, k)).strip()
            if v:
                parts.append(heading_lines(t).replace("\n", " ") + ": " + v)
        if str(iid).startswith(conversions.POULTRY + "|"):
            rows = getattr(self, "poultry_rows", [])
            try:
                det = rows[int(str(iid).split("|", 1)[1])].get("details", "")
            except (IndexError, ValueError):
                det = ""
            if det:
                parts.append("Details: " + det)
        return parts

    def show_detail(self, tree):
        info = self.tables.get(str(tree))
        if info is None:
            return
        sel = [iid for iid in tree.selection() if tree.exists(iid)]
        if not sel:
            info["detail"].configure(text=self.DETAIL_HINT, fg=STEEL,
                                     font=(self.app.family, 10))
            return
        # 0.3.19: the picked row reads in bold so it stands out from the table
        info["detail"].configure(text="   |   ".join(self.row_lines(tree, sel[0])), fg=CHARCOAL,
                                 font=(self.app.family, 10, "bold"))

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

    def build_pans_tab(self):
        """Pans & Scoops: three "Show:" buttons switch between Hotel Pans, Sheet Trays and
        Scoops, so only one table is on screen at a time (stupid simple, no side scroll)."""
        fam = self.app.family
        page = tk.Frame(self.nb, bg=BG)
        self.nb.add(page, text=conversions.PANS_TAB)
        self.pan_rows = conversions.load_pans()
        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", pady=(6, 2))
        tk.Label(bar, text="Show:", font=(fam, 11, "bold"), fg=CHARCOAL, bg=BG).pack(
            side="left", padx=(0, 8))
        self.pan_choice = tk.StringVar(value=conversions.PAN_SECTIONS[0])
        self.pan_buttons = {}
        for sec in conversions.PAN_SECTIONS:
            b = tk.Radiobutton(bar, text=sec, value=sec, variable=self.pan_choice,
                               indicatoron=False, font=(fam, 11), padx=14, pady=3,
                               bg="#FFFFFF", fg=CHARCOAL, selectcolor="#D6E4F0",
                               activebackground="#E8EEF4", relief="groove", bd=1,
                               highlightthickness=1, command=self.show_pan_section)
            b.pack(side="left", padx=(0, 6))
            self.pan_buttons[sec] = b
        self.pan_note = tk.Label(page, text="", bg=BG, fg=STEEL, font=(fam, 10), anchor="w",
                                 justify="left", wraplength=960)
        self.pan_note.pack(fill="x", pady=(2, 4))
        page.bind("<Configure>", lambda e: self.pan_note.configure(
            wraplength=max(300, e.width - 20)), add="+")
        self.pan_pages = {}
        self.pan_trees = {}
        holder = tk.Frame(page, bg=BG)
        holder.pack(fill="both", expand=True)
        for sec in conversions.PAN_SECTIONS:
            sub = tk.Frame(holder, bg=BG)
            tree = self.make_tree(sub, PAN_COLS[sec])
            cols = PAN_COLS[sec]
            n = 0
            for r in self.pan_rows:
                if r["section"] == sec:
                    tree.insert("", "end", iid=f"{sec}|{n}", values=tuple(r[k] for k, *_ in cols))
                    n += 1
            self.pan_pages[sec] = sub
            self.pan_trees[sec] = tree
        self.show_pan_section()

    def show_pan_section(self, sec=None):
        if sec is not None:
            self.pan_choice.set(sec)
        sec = self.pan_choice.get()
        for name, sub in self.pan_pages.items():
            if name == sec:
                sub.pack(fill="both", expand=True)
            else:
                sub.pack_forget()
        self.pan_note.configure(text=conversions.PAN_SECTION_NOTES[sec])
        self.after_idle(lambda: self.fit_columns(self.pan_trees[sec]))

    def build_meat_tab(self):
        """0.3.19 Meat Cuts: "Show:" buttons switch between Beef, Pork and Lamb, one table at
        a time, the same way Pans & Scoops works. Read-only, like every other tab."""
        fam = self.app.family
        page = tk.Frame(self.nb, bg=BG)
        self.nb.add(page, text=conversions.MEAT_TAB)
        self.meat_rows = conversions.load_meat()
        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x", pady=(6, 2))
        tk.Label(bar, text="Show:", font=(fam, 11, "bold"), fg=CHARCOAL, bg=BG).pack(
            side="left", padx=(0, 8))
        self.meat_choice = tk.StringVar(value=conversions.MEAT_SPECIES[0])
        self.meat_buttons = {}
        for sp in conversions.MEAT_SPECIES:
            n = sum(1 for r in self.meat_rows if r["species"] == sp)
            b = tk.Radiobutton(bar, text=f"{sp} ({n})", value=sp, variable=self.meat_choice,
                               indicatoron=False, font=(fam, 11), padx=14, pady=3,
                               bg="#FFFFFF", fg=CHARCOAL, selectcolor="#D6E4F0",
                               activebackground="#E8EEF4", relief="groove", bd=1,
                               highlightthickness=1, command=self.show_meat_species)
            b.pack(side="left", padx=(0, 6))
            self.meat_buttons[sp] = b
        self.meat_note = tk.Label(page, text="", bg=BG, fg=STEEL, font=(fam, 10), anchor="w",
                                  justify="left", wraplength=960)
        self.meat_note.pack(fill="x", pady=(2, 4))
        page.bind("<Configure>", lambda e: self.meat_note.configure(
            wraplength=max(300, e.width - 20)), add="+")
        self.meat_pages = {}
        self.meat_trees = {}
        holder = tk.Frame(page, bg=BG)
        holder.pack(fill="both", expand=True)
        for sp in conversions.MEAT_SPECIES:
            sub = tk.Frame(holder, bg=BG)
            tree = self.make_tree(sub, MEAT_COLS)
            n = 0
            for r in self.meat_rows:
                if r["species"] == sp:
                    tree.insert("", "end", iid=f"{sp}|{n}",
                                values=meat_row_values(r))
                    n += 1
            self.meat_pages[sp] = sub
            self.meat_trees[sp] = tree
        # 0.3.26: Poultry after Lamb, with its own columns.
        self.poultry_rows = conversions.load_poultry()
        n = len(self.poultry_rows)
        b = tk.Radiobutton(bar, text=f"{conversions.POULTRY} ({n})", value=conversions.POULTRY,
                           variable=self.meat_choice,
                           indicatoron=False, font=(fam, 11), padx=14, pady=3,
                           bg="#FFFFFF", fg=CHARCOAL, selectcolor="#D6E4F0",
                           activebackground="#E8EEF4", relief="groove", bd=1,
                           highlightthickness=1, command=self.show_meat_species)
        b.pack(side="left", padx=(0, 6))
        self.meat_buttons[conversions.POULTRY] = b
        sub = tk.Frame(holder, bg=BG)
        tree = self.make_tree(sub, POULTRY_COLS)
        for i, r in enumerate(self.poultry_rows):
            tree.insert("", "end", iid=f"{conversions.POULTRY}|{i}",
                        values=poultry_row_values(r))
        self.meat_pages[conversions.POULTRY] = sub
        self.meat_trees[conversions.POULTRY] = tree
        self.show_meat_species()

    def show_meat_species(self, sp=None):
        if sp is not None:
            self.meat_choice.set(sp)
        sp = self.meat_choice.get()
        for name, sub in self.meat_pages.items():
            if name == sp:
                sub.pack(fill="both", expand=True)
            else:
                sub.pack_forget()
        if sp == conversions.POULTRY:
            self.meat_note.configure(text=conversions.POULTRY_NOTE)
        else:
            self.meat_note.configure(text=conversions.MEAT_SPECIES_NOTES[sp])
        self.after_idle(lambda: self.fit_columns(self.meat_trees[sp]))

    def show_meat_in_tab(self, r):
        sp = r["species"]
        idx = [x for x in self.meat_rows if x["species"] == sp].index(r)
        self.search_var.set("")
        self.nb.select(len(conversions.SECTIONS) + 1)
        self.show_meat_species(sp)
        tree = self.meat_trees[sp]
        iid = f"{sp}|{idx}"
        if tree.exists(iid):
            tree.selection_set(iid)
            tree.see(iid)
            focus_list(tree)

    def show_poultry_in_tab(self, r):
        idx = self.poultry_rows.index(r)
        self.search_var.set("")
        self.nb.select(len(conversions.SECTIONS) + 1)
        self.show_meat_species(conversions.POULTRY)
        tree = self.meat_trees[conversions.POULTRY]
        iid = f"{conversions.POULTRY}|{idx}"
        if tree.exists(iid):
            tree.selection_set(iid)
            tree.see(iid)
            focus_list(tree)

    def show_pan_in_tab(self, r):
        sec = r["section"]
        idx = [x for x in self.pan_rows if x["section"] == sec].index(r)
        self.search_var.set("")
        self.nb.select(len(conversions.SECTIONS))
        self.show_pan_section(sec)
        tree = self.pan_trees[sec]
        iid = f"{sec}|{idx}"
        if tree.exists(iid):
            tree.selection_set(iid)
            tree.see(iid)
            focus_list(tree)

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
        pan_hits = conversions.search_pans(self.pan_rows, q)
        meat_hits = conversions.search_meat(self.meat_rows, q)
        poultry_hits = conversions.search_poultry(self.poultry_rows, q)
        self.nb.pack_forget()
        self.results_page.pack(fill="both", expand=True)
        self.results.delete(*self.results.get_children())
        self.hits = hits + pan_hits + meat_hits + poultry_hits
        for i, r in enumerate(hits):
            name = r["item"] if not r["group"] or r["section"] == "Basics" else \
                f"{r['group']}: {r['item']}"
            self.results.insert("", "end", iid=str(i),
                                values=(r["section"], name, detail_text(r), r["source"]))
        for i, r in enumerate(pan_hits, len(hits)):
            self.results.insert("", "end", iid=str(i),
                                values=(conversions.PANS_TAB + ": " + r["section"],
                                        conversions.pan_item_name(r), pan_detail_text(r),
                                        r["source"]))
        for i, r in enumerate(meat_hits, len(hits) + len(pan_hits)):
            self.results.insert("", "end", iid=str(i),
                                values=(conversions.MEAT_TAB + ": " + r["species"],
                                        conversions.meat_item_name(r), meat_detail_text(r),
                                        r["source"]))
        for i, r in enumerate(poultry_hits, len(hits) + len(pan_hits) + len(meat_hits)):
            self.results.insert("", "end", iid=str(i),
                                values=(conversions.MEAT_TAB + ": " + conversions.POULTRY,
                                        conversions.meat_item_name(r), meat_detail_text(r),
                                        r["source"]))
        self.fit_columns(self.results)
        hits = self.hits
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
        if r in self.pan_rows:
            self.show_pan_in_tab(r)
            return
        if r in self.meat_rows:
            self.show_meat_in_tab(r)
            return
        if r in self.poultry_rows:
            self.show_poultry_in_tab(r)
            return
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
