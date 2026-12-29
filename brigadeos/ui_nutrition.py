# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Nutrition screen, USDA SR Legacy food matcher, and Enter from Label dialog (0.3.25-beta)."""
import tkinter as tk
from tkinter import ttk

from . import nutrition
from .ui_common import (
    BG, CHARCOAL, LOW_FG, STEEL, ZEBRA_BG, ZEBRA_TAG,
    StripedTreeview, center_dialog, confirm, focus_list, modal,
    row_menu,
)


COLUMNS = [
    ("n", "#", 34, "e"),
    ("item", "Inventory item", 214, "w"),
    ("area", "Storage", 104, "w"),
    ("source", "Nutrition source", 322, "w"),
    ("basis", "Numbers are", 104, "w"),
    ("kcal", "Calories", 76, "e"),
    ("protein", "Protein g", 82, "e"),
    ("fat", "Fat g", 60, "e"),
    ("carbs", "Carbs g", 72, "e"),
    ("sodium", "Sodium mg", 92, "e"),
]


class NutritionScreen(tk.Frame):
    """Inventory nutrition table: match purchased items to USDA, enter from label, or open prep recipes."""

    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=14, pady=12)
        self.app = app
        self.filter_mode = "all"   # "all" or "unlinked"
        self._items_by_id = {}
        self._info_by_id = {}
        f = app.family

        # Top navigation bar
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="‹ Home", command=self.go_home,
                   style="Small.TButton", width=0).pack(side="left")
        tk.Label(top, text="Nutrition", font=(f, 20, "bold"), fg=CHARCOAL, bg=BG).pack(
            side="left", padx=(14, 14))
        ttk.Button(top, text="Inventory ›", command=self.go_inventory,
                   style="Small.TButton", width=0).pack(side="left")

        has_usda = nutrition.usda_available(app.db)
        src_text = (nutrition.USDA_SOURCE_LABEL if has_usda
                    else "Optional USDA add-on not installed")
        self.source_lbl = tk.Label(top, text=src_text, font=(f, 10),
                                   fg=STEEL if has_usda else LOW_FG, bg=BG)
        self.source_lbl.pack(side="right")

        # Search + filter bar
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="Search:", font=(f, 10), fg=CHARCOAL, bg=BG).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        self.search_entry = tk.Entry(bar, textvariable=self.search_var, font=(f, 10),
                                     width=32, relief="solid", bd=1)
        self.search_entry.pack(side="left", padx=(6, 10))
        tk.Label(bar, text="Inventory item or nutrition source", font=(f, 9), fg=STEEL,
                 bg=BG).pack(side="left")

        self.unlinked_btn = ttk.Button(
            bar, text="",
            command=lambda: self.set_filter("unlinked"),
            style="Small.TButton",
        )
        self.unlinked_btn.pack(side="right")
        self.all_btn = ttk.Button(
            bar, text="",
            command=lambda: self.set_filter("all"),
            style="Small.TButton",
        )
        self.all_btn.pack(side="right", padx=(0, 6))

        # Footer notes (packed bottom first so they never get pushed off screen)
        notes = tk.Frame(self, bg=BG)
        notes.pack(side="bottom", fill="x", pady=(6, 0))
        tk.Label(notes, text="* Not linked yet or incomplete prep recipe: blank is not zero.",
                 font=(f, 9), fg=LOW_FG, bg=BG, anchor="w").pack(fill="x")
        tk.Label(notes, text="House-Made items get their nutrition from their prep recipe.",
                 font=(f, 9), fg=STEEL, bg=BG, anchor="w").pack(fill="x")
        tk.Label(
            notes,
            text=("Pick a row. Click Open Prep Recipe › for a House-Made item, or Search USDA… "
                  "for a purchased item. If a purchased item is not in USDA, "
                  "click Enter from Label…."),
            font=(f, 9), fg=STEEL, bg=BG, anchor="w",
        ).pack(fill="x")

        # Action bar above footer notes
        actions = tk.Frame(self, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        self.primary_btn = ttk.Button(
            actions, text="Search USDA…",
            command=self.on_primary, style="Small.TButton",
        )
        self.primary_btn.pack(side="left", padx=(0, 8))
        self.clear_btn = ttk.Button(
            actions, text="Clear Link",
            command=self.on_clear, style="Small.TButton", width=0,
        )
        self.clear_btn.pack(side="left")
        self.label_btn = ttk.Button(
            actions, text="Enter from Label…",
            command=self.on_label, style="Small.TButton", width=0,
        )
        self.label_btn.pack(side="left", padx=(8, 0))
        self.summary_lbl = tk.Label(actions, text="", font=(f, 9), fg=STEEL, bg=BG)
        self.summary_lbl.pack(side="right")

        # Table
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True)
        col_ids = [c[0] for c in COLUMNS]
        self.tree = StripedTreeview(wrap, columns=col_ids, show="headings", selectmode="browse")
        for cid, heading, width, anchor in COLUMNS:
            self.tree.heading(cid, text=heading, anchor=anchor)
            self.tree.column(cid, width=width, minwidth=36, anchor=anchor,
                             stretch=(cid == "source"))
        self.tree.tag_configure("unlinked", foreground=LOW_FG)
        self.tree.tag_configure("unlinked_zebra", foreground=LOW_FG, background=ZEBRA_BG)
        self.tree.tag_configure("prep", foreground=CHARCOAL)
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        # 0.3.30: on a narrow window the nutrient columns ran off the right edge with no
        # way to reach them. A side-to-side scroll bar shows only if they still do not fit.
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)

        def xset(first, last, hsb=hsb):
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()
            hsb.set(first, last)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=xset)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        hsb.grid_remove()
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        self.tree.hsb = hsb
        self.tree.bind("<Configure>", lambda _e: self.fit_columns(), add="+")

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._sync_buttons())
        self.tree.bind("<Double-1>", lambda _e: self.on_primary())
        self.tree.bind("<Return>", lambda _e: self.on_primary())
        row_menu(self.tree, self._context_menu_entries)

        self.refresh()
        focus_list(self.tree)

    def fit_columns(self):
        """0.3.30: on a small screen, show every nutrient column and every full heading.

        Columns that are too narrow for their heading get the few pixels they need, and
        the wide text columns (Nutrition source, then Inventory item, then Storage) give
        up spare room, never going below their own heading. Wide windows keep the normal
        widths. Only column widths change."""
        import tkinter.font as tkfont
        tree = self.tree
        avail = tree.winfo_width() - 2
        if avail <= 1:
            return
        if not hasattr(self, "_nut_font"):
            spec = ttk.Style(tree).lookup("Treeview.Heading", "font")
            self._nut_font = (tkfont.Font(root=tree, font=spec) if spec
                              else tkfont.nametofont("TkHeadingFont"))
        base = {cid: width for cid, _h, width, _a in COLUMNS}
        need = {cid: self._nut_font.measure(h) + 14 for cid, h, _w, _a in COLUMNS}
        widths = dict(base)
        if sum(base.values()) > avail or any(base[c] < need[c] for c in base):
            for c in widths:
                widths[c] = max(base[c], need[c])
            over = sum(widths.values()) - avail
            for c in ("source", "item", "area"):
                if over <= 0:
                    break
                give = min(over, max(0, widths[c] - need[c]))
                widths[c] -= give
                over -= give
        for c, w in widths.items():
            if int(tree.column(c, "width")) != w or int(tree.column(c, "minwidth")) > w:
                tree.column(c, width=w, minwidth=min(36, w))

    def go_home(self):
        from .ui import HomeScreen
        self.app.show(HomeScreen)

    def go_inventory(self):
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    def set_filter(self, mode):
        self.filter_mode = mode
        self.refresh()

    def _context_menu_entries(self, iid=None):
        # row_menu passes the row under the mouse ('' on empty space) and selects it first.
        if iid is not None and not iid:
            return []
        if iid:
            try:
                key = int(iid)
            except ValueError:
                return []
            item, info = self._items_by_id.get(key), self._info_by_id.get(key)
        else:
            item, info = self._selected()
        if not item or not info:
            return []
        if info["is_prep_linked"]:
            return [("Open Prep Recipe ›", self.on_primary)]
        label_txt = "Change Label…" if info["status"] == "label" else "Enter from Label…"
        entries = [
            ("Search USDA…", self.on_primary),
            (label_txt, self.on_label),
        ]
        if info["status"] in ("linked", "label"):
            entries.append(("Clear Link", self.on_clear))
        return entries

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            return None, None
        iid = int(sel[0])
        return self._items_by_id.get(iid), self._info_by_id.get(iid)

    def refresh(self, select_id=None):
        prev = select_id
        if prev is None:
            sel = self.tree.selection()
            if sel:
                try:
                    prev = int(sel[0])
                except ValueError:
                    prev = None

        items = sorted(self.app.db.list_items(), key=lambda it: (it["description"] or "").lower())
        self._items_by_id = {it["id"]: it for it in items}
        self._info_by_id = {it["id"]: nutrition.item_nutrition(self.app.db, it) for it in items}

        n_all = len(items)
        n_linked = sum(1 for info in self._info_by_id.values() if info["status"] == "linked")
        n_label = sum(1 for info in self._info_by_id.values() if info["status"] == "label")
        n_prep = sum(1 for info in self._info_by_id.values() if info["is_prep_linked"])
        n_unlinked = sum(1 for info in self._info_by_id.values() if info["status"] == "unlinked")

        all_prefix = "• " if self.filter_mode == "all" else ""
        unl_prefix = "• " if self.filter_mode == "unlinked" else ""
        self.all_btn.config(text=f"{all_prefix}All items ({n_all})")
        self.unlinked_btn.config(text=f"{unl_prefix}Not linked yet ({n_unlinked})")
        self.summary_lbl.config(
            text=(f"{n_linked} linked · {n_label} from label · "
                  f"{n_prep} from prep recipe · {n_unlinked} not linked yet")
        )

        q = self.search_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        shown_ids = []
        row_num = 0
        for it in items:
            info = self._info_by_id[it["id"]]
            if self.filter_mode == "unlinked" and info["status"] != "unlinked":
                continue
            if q:
                hay = f"{it['description']} {it['area']} {info['source_text']}".lower()
                if q not in hay:
                    continue
            row_num += 1
            vals = info["display_values"]
            if info["status"] == "unlinked":
                src = "Not linked yet *"
                basis = ""
                kcal = pro = fat = carb = sod = ""
            else:
                src = (nutrition.shorten_usda_display(info["source_text"], max_len=40)
                       if info["status"] == "linked" else info["source_text"])
                basis = info["display_basis"]
                if vals is not None:
                    star = "*" if info["status"] == "prep_incomplete" else ""
                    kcal = (f"{nutrition.fmt_kcal(vals['kcal'])}{star}"
                            if vals["kcal"] is not None else "")
                    pro = (f"{nutrition.fmt_macro(vals['protein'])}{star}"
                           if vals["protein"] is not None else "")
                    fat = (f"{nutrition.fmt_macro(vals['fat'])}{star}"
                           if vals["fat"] is not None else "")
                    carb = (f"{nutrition.fmt_macro(vals['carbs'])}{star}"
                            if vals["carbs"] is not None else "")
                    sod = (f"{nutrition.fmt_sodium(vals['sodium'])}{star}"
                           if vals["sodium"] is not None else "")
                else:
                    kcal = pro = fat = carb = sod = ""

            tags = ()
            is_zebra = (row_num % 2 == 0)
            if info["status"] == "unlinked":
                tags = ("unlinked_zebra",) if is_zebra else ("unlinked",)
            elif is_zebra:
                tags = (ZEBRA_TAG,)

            iid_str = str(it["id"])
            self.tree.insert(
                "", "end", iid=iid_str,
                values=(row_num, it["description"], it["area"], src, basis,
                        kcal, pro, fat, carb, sod),
                tags=tags,
            )
            shown_ids.append(iid_str)

        if prev is not None and str(prev) in shown_ids:
            self.tree.selection_set(str(prev))
            self.tree.focus(str(prev))
            self.tree.see(str(prev))
        elif shown_ids:
            self.tree.selection_set(shown_ids[0])
            self.tree.focus(shown_ids[0])

        self._sync_buttons()

    def _sync_buttons(self):
        item, info = self._selected()
        if not item or not info:
            self.primary_btn.config(text="Search USDA…", state="disabled")
            self.clear_btn.config(state="disabled")
            self.label_btn.config(text="Enter from Label…", state="disabled")
            return
        if info["is_prep_linked"]:
            self.primary_btn.config(text="Open Prep Recipe ›", state="normal")
            self.clear_btn.config(state="disabled")
            self.label_btn.config(text="Enter from Label…", state="disabled")
        else:
            self.primary_btn.config(text="Search USDA…", state="normal")
            can_clear = info["status"] in ("linked", "label")
            self.clear_btn.config(state="normal" if can_clear else "disabled")
            lbl_txt = "Change Label…" if info["status"] == "label" else "Enter from Label…"
            self.label_btn.config(text=lbl_txt, state="normal")

    def on_primary(self):
        item, info = self._selected()
        if not item or not info:
            return
        if info["is_prep_linked"]:
            rid = item.get("recipe_id")
            if rid and self.app.db.get_recipe(rid):
                from .ui_recipes import DishScreen
                self.app.show(DishScreen, rid, "recipe")
            return
        USDAMatchDialog(self, item)

    def on_label(self):
        item, info = self._selected()
        if not item or not info or info["is_prep_linked"]:
            return
        LabelEntryDialog(self, item)

    def on_clear(self):
        item, info = self._selected()
        if not item or not info:
            return
        if info["is_prep_linked"] or info["status"] not in ("linked", "label"):
            return
        kind = "label nutrition" if info["status"] == "label" else "USDA food link"
        if not confirm(
            self, "Clear nutrition link",
            f"Clear the {kind} for '{item['description']}'?\n\n"
            "Its nutrition numbers will go back to blank (not zero).",
        ):
            return
        self.app.db.clear_item_nutrition(item["id"])
        self.refresh(select_id=item["id"])


class LabelEntryDialog(tk.Toplevel):
    """Enter or edit per-serving Nutrition Facts label numbers for an inventory item."""

    def __init__(self, screen, item, on_chosen=None):
        super().__init__(screen)
        self.screen = screen
        self.app = screen.app
        self.item = item
        self.on_chosen = on_chosen   # Inventory item window: keep the label until Save
        self._calc = None
        f = self.app.family
        is_edit = nutrition.item_has_label(item)
        title_verb = "Change Label" if is_edit else "Enter from Label"
        self.title(f"{title_verb} — {item['description']}")
        self.configure(bg=BG)
        self.geometry("900x610")

        body = tk.Frame(self, bg=BG, padx=16, pady=12)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=f"Item: {item['description']} ({item['area']}, unit: {item['unit']})",
            font=(f, 12, "bold"), fg=CHARCOAL, bg=BG, anchor="w",
        ).pack(fill="x")
        tk.Label(
            body,
            text=("Copy the Nutrition Facts label as printed. "
                  "BrigadeOS works out the per 100 g numbers. You do not do the math."),
            font=(f, 10), fg=STEEL, bg=BG, anchor="w",
        ).pack(fill="x", pady=(2, 10))

        # Footer packed bottom first so buttons never get pushed off
        foot = tk.Frame(body, bg=BG)
        foot.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(foot, text="Cancel", command=self.destroy,
                   style="Small.TButton", width=0).pack(side="right")
        self.save_btn = ttk.Button(foot, text="Save Label", command=self.on_save,
                                   style="Small.TButton", width=0)
        self.save_btn.pack(side="right", padx=(0, 8))

        cols = tk.Frame(body, bg=BG)
        cols.pack(fill="both", expand=True)

        # ---------- Left: Nutrition Facts panel ----------
        outer = tk.Frame(cols, bg="black", padx=2, pady=2)
        outer.pack(side="left", anchor="n")
        nf = tk.Frame(outer, bg="white", padx=10, pady=6)
        nf.pack()

        tk.Label(nf, text="Nutrition Facts", font=(f, 24, "bold"),
                 fg="black", bg="white", anchor="w").pack(fill="x")
        tk.Frame(nf, bg="black", height=1).pack(fill="x", pady=(2, 4))

        def rule(h, pady=(3, 3)):
            tk.Frame(nf, bg="black", height=h).pack(fill="x", pady=pady)

        def make_entry(parent, var, width=7, justify="right"):
            return tk.Entry(
                parent, textvariable=var, width=width, justify=justify,
                font=(f, 11), relief="solid", bd=1,
                highlightthickness=1, highlightbackground="#9AA3AB",
                highlightcolor="#3B6EA5",
            )

        # Initial values when reopening a saved label
        saved_mode = item.get("label_serving_mode") if is_edit else None
        if saved_mode not in ("wt", "pkg"):
            saved_mode = "wt"
        saved_unit = item.get("label_serving_unit") if is_edit else "g"
        if saved_unit not in ("g", "oz", "mL"):
            saved_unit = "g"

        def _fmt_init(v):
            if v is None:
                return ""
            return f"{float(v):g}"

        saved_wt = _fmt_init(item.get("label_serving_weight")) if is_edit else ""

        # Serving size as printed
        r = tk.Frame(nf, bg="white")
        r.pack(fill="x")
        tk.Label(r, text="Serving size as printed", font=(f, 10, "bold"),
                 fg="black", bg="white").pack(side="left")
        self.serving_text_var = tk.StringVar(
            value=(item.get("label_serving_text") or "") if is_edit else ""
        )
        make_entry(r, self.serving_text_var, width=16, justify="left").pack(side="right")

        self.mode_var = tk.StringVar(value=saved_mode)
        rb1 = tk.Radiobutton(
            nf, text="The Serving Line Gives a Weight (g, oz, or mL)",
            variable=self.mode_var, value="wt", command=self._sync_mode,
            font=(f, 10), bg="white", fg="black", activebackground="white",
            anchor="w", highlightthickness=0,
        )
        rb1.pack(fill="x", pady=(6, 0))
        w1 = tk.Frame(nf, bg="white")
        w1.pack(fill="x", padx=(26, 0))
        tk.Label(w1, text="Serving weight", font=(f, 10),
                 fg="black", bg="white").pack(side="left")
        self.wt_unit_var = tk.StringVar(value=saved_unit if saved_mode == "wt" else "g")
        self.wt_unit_cb = ttk.Combobox(
            w1, textvariable=self.wt_unit_var, values=["g", "oz", "mL"],
            width=4, state="readonly", font=(f, 10),
        )
        self.wt_unit_cb.pack(side="right")
        self.wt_val_var = tk.StringVar(value=saved_wt if saved_mode == "wt" else "")
        self.wt_entry = make_entry(w1, self.wt_val_var)
        self.wt_entry.pack(side="right", padx=(0, 4))

        rb2 = tk.Radiobutton(
            nf, text='The Serving Line Says "1 Package" (or 1 Bag, 1 Pouch)',
            variable=self.mode_var, value="pkg", command=self._sync_mode,
            font=(f, 10), bg="white", fg="black", activebackground="white",
            anchor="w", highlightthickness=0,
        )
        rb2.pack(fill="x", pady=(6, 0))
        w2 = tk.Frame(nf, bg="white")
        w2.pack(fill="x", padx=(26, 0))
        tk.Label(w2, text="Net weight from the front", font=(f, 10),
                 fg="black", bg="white").pack(side="left")
        self.pkg_unit_var = tk.StringVar(value=saved_unit if saved_mode == "pkg" else "g")
        self.pkg_unit_cb = ttk.Combobox(
            w2, textvariable=self.pkg_unit_var, values=["g", "oz", "mL"],
            width=4, state="readonly", font=(f, 10),
        )
        self.pkg_unit_cb.pack(side="right")
        self.pkg_val_var = tk.StringVar(value=saved_wt if saved_mode == "pkg" else "")
        self.pkg_entry = make_entry(w2, self.pkg_val_var)
        self.pkg_entry.pack(side="right", padx=(0, 4))
        tk.Label(
            nf, text="If the front shows both oz and g, type the grams.",
            font=(f, 9), fg=STEEL, bg="white", anchor="w",
        ).pack(fill="x", padx=(26, 0))

        rule(8, (6, 2))
        r = tk.Frame(nf, bg="white")
        r.pack(fill="x")
        tk.Label(r, text="Calories", font=(f, 18, "bold"),
                 fg="black", bg="white").pack(side="left")
        self.kcal_var = tk.StringVar(value=_fmt_init(item.get("label_kcal")) if is_edit else "")
        make_entry(r, self.kcal_var).pack(side="right")

        rule(4, (2, 2))
        self.fat_var = tk.StringVar(value=_fmt_init(item.get("label_fat")) if is_edit else "")
        self.sodium_var = tk.StringVar(value=_fmt_init(item.get("label_sodium")) if is_edit else "")
        self.carbs_var = tk.StringVar(value=_fmt_init(item.get("label_carbs")) if is_edit else "")
        self.protein_var = tk.StringVar(value=_fmt_init(item.get("label_protein")) if is_edit else "")

        for name, var, unit in (
            ("Total Fat", self.fat_var, "g"),
            ("Total Carbohydrate", self.carbs_var, "g"),
            ("Protein", self.protein_var, "g"),
            ("Sodium", self.sodium_var, "mg"),
        ):
            r = tk.Frame(nf, bg="white")
            r.pack(fill="x", pady=2)
            tk.Label(r, text=name, font=(f, 11, "bold"),
                     fg="black", bg="white").pack(side="left")
            tk.Label(r, text=unit, font=(f, 11), fg="black", bg="white",
                     width=3, anchor="w").pack(side="right")
            make_entry(r, var).pack(side="right", padx=(0, 4))
            rule(1, (1, 1))

        tk.Label(
            nf,
            text="Leave off saturated fat, fiber, sugars, and vitamins.\nBrigadeOS does not use them.",
            font=(f, 9), fg=STEEL, bg="white", anchor="w", justify="left",
        ).pack(fill="x", pady=(4, 2))

        # ---------- Right: Saved as preview ----------
        right = tk.Frame(cols, bg=BG, padx=18)
        right.pack(side="left", fill="both", expand=True, anchor="n")
        tk.Label(right, text="Saved as", font=(f, 13, "bold"),
                 fg=CHARCOAL, bg=BG, anchor="w").pack(fill="x")

        card = tk.Frame(right, bg="white", highlightbackground="#C9CED3",
                        highlightthickness=1, padx=12, pady=8)
        card.pack(fill="x", pady=(6, 8))
        hdr = tk.Frame(card, bg="white")
        hdr.pack(fill="x")
        tk.Label(hdr, text="Nutrition source: From label", font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="white").pack(side="left")
        self.basis_lbl = tk.Label(hdr, text="per 100 g", font=(f, 10),
                                  fg=STEEL, bg="white")
        self.basis_lbl.pack(side="right")
        tk.Frame(card, bg="#C9CED3", height=1).pack(fill="x", pady=(6, 4))

        self.result_labels = {}
        for key, label_txt in (
            ("kcal", "Calories"),
            ("protein", "Protein g"),
            ("fat", "Fat g"),
            ("carbs", "Carbs g"),
            ("sodium", "Sodium mg"),
        ):
            r = tk.Frame(card, bg="white")
            r.pack(fill="x", pady=1)
            tk.Label(r, text=label_txt, font=(f, 11),
                     fg=CHARCOAL, bg="white").pack(side="left")
            val_lbl = tk.Label(r, text="—", font=(f, 12, "bold"),
                               fg=STEEL, bg="white")
            val_lbl.pack(side="right")
            self.result_labels[key] = val_lbl

        self.status_lbl = tk.Label(right, text="", font=(f, 10, "bold"),
                                   fg=CHARCOAL, bg=BG, anchor="w", justify="left",
                                   wraplength=360)
        self.status_lbl.pack(fill="x")
        self.math_lbl = tk.Label(right, text="", font=(f, 9), fg=STEEL, bg=BG,
                                 anchor="w", justify="left", wraplength=360)
        self.math_lbl.pack(fill="x", pady=(2, 8))
        self.hint_lbl = tk.Label(right, text="", font=(f, 9), fg=STEEL, bg=BG,
                                 anchor="w", justify="left", wraplength=360)
        self.hint_lbl.pack(fill="x")

        # Live recalculation on any input change
        for v in (
            self.wt_val_var, self.wt_unit_var,
            self.pkg_val_var, self.pkg_unit_var,
            self.kcal_var, self.fat_var, self.carbs_var,
            self.protein_var, self.sodium_var,
        ):
            v.trace_add("write", lambda *_: self._recalc())

        self.bind("<Escape>", lambda _e: self.destroy())
        self._sync_mode()
        center_dialog(self, self.app)
        modal(self, self.app)

    def _active_weight_and_unit(self):
        if self.mode_var.get() == "pkg":
            return self.pkg_val_var.get().strip(), self.pkg_unit_var.get().strip()
        return self.wt_val_var.get().strip(), self.wt_unit_var.get().strip()

    def _sync_mode(self):
        is_pkg = (self.mode_var.get() == "pkg")
        if is_pkg:
            self.wt_entry.config(state="disabled")
            self.wt_unit_cb.config(state="disabled")
            self.pkg_entry.config(state="normal")
            self.pkg_unit_cb.config(state="readonly")
        else:
            self.wt_entry.config(state="normal")
            self.wt_unit_cb.config(state="readonly")
            self.pkg_entry.config(state="disabled")
            self.pkg_unit_cb.config(state="disabled")
        self._recalc()

    @staticmethod
    def _parse_num(raw):
        txt = (raw or "").strip().replace(",", "")
        if not txt:
            return None
        try:
            v = float(txt)
        except ValueError:
            return None
        if v != v or v == float("inf") or v == float("-inf"):
            return None
        return v

    def _recalc(self):
        raw_wt, unit = self._active_weight_and_unit()
        basis_txt = "per 100 mL" if unit == "mL" else "per 100 g"
        self.basis_lbl.config(text=basis_txt)

        sw = self._parse_num(raw_wt)
        if sw is None or sw <= 0:
            self._calc = None
            for lbl in self.result_labels.values():
                lbl.config(text="—", fg=STEEL)
            self.status_lbl.config(text="No serving weight yet.", fg=LOW_FG,
                                   font=(self.app.family, 10, "bold"))
            if self.mode_var.get() == "pkg":
                self.math_lbl.config(
                    text=("Type the net weight from the front of the package.\n"
                          "If it is not printed, weigh one unopened package.\n\n"
                          "BrigadeOS will not guess the weight. Until then, Save Label stays off,\n"
                          "this item stays Not linked yet * and its numbers stay blank."),
                    fg=CHARCOAL,
                )
            else:
                self.math_lbl.config(
                    text=("Type the serving weight in g, oz, or mL.\n\n"
                          "BrigadeOS will not guess the weight. Until then, Save Label stays off,\n"
                          "this item stays Not linked yet * and its numbers stay blank."),
                    fg=CHARCOAL,
                )
            self.hint_lbl.config(text="")
            self.save_btn.config(state="disabled")
            return

        kcal = self._parse_num(self.kcal_var.get())
        protein = self._parse_num(self.protein_var.get())
        fat = self._parse_num(self.fat_var.get())
        carbs = self._parse_num(self.carbs_var.get())
        sodium = self._parse_num(self.sodium_var.get())

        calc = nutrition.convert_label_to_per_100(
            sw, unit, kcal, protein, fat, carbs, sodium
        )
        if calc is None:
            self._calc = None
            for lbl in self.result_labels.values():
                lbl.config(text="—", fg=STEEL)
            self.status_lbl.config(
                text="Type all five numbers from the label.",
                fg=CHARCOAL, font=(self.app.family, 10, "bold"),
            )
            self.math_lbl.config(
                text="Use 0 if the label says 0. Numbers cannot be negative.",
                fg=STEEL,
            )
            self.hint_lbl.config(text="")
            self.save_btn.config(state="disabled")
            return

        self._calc = {
            "mode": self.mode_var.get(),
            "serving_text": self.serving_text_var.get().strip(),
            "serving_weight": sw,
            "serving_unit": unit,
            "raw": {"kcal": kcal, "protein": protein, "fat": fat, "carbs": carbs, "sodium": sodium},
            "calc": calc,
        }
        self.basis_lbl.config(text=calc["basis_label"])
        for k, lbl in self.result_labels.items():
            lbl.config(text=f"{calc['per_100'][k]:,.1f}", fg=CHARCOAL)
        self.status_lbl.config(
            text=calc["scale_note"], fg=CHARCOAL, font=(self.app.family, 10),
        )
        self.math_lbl.config(text="\n".join(calc["math_lines"]), fg=STEEL)
        self.hint_lbl.config(
            text="Check these against the label before saving.\nSaving marks this item From label."
        )
        self.save_btn.config(state="normal")

    def on_save(self):
        if not self._calc:
            return
        if nutrition.item_has_usda(self.item):
            if not confirm(
                self, "Replace USDA food match",
                f"'{self.item['description']}' is currently matched to a USDA food.\n\n"
                "Replace that USDA match with these label numbers?",
            ):
                return
        d = self._calc
        calc = d["calc"]
        p100 = calc["per_100"]
        raw = d["raw"]
        g_each = calc["base_amount"] if (d["mode"] == "pkg" and calc["basis"] == "100g") else None
        if self.on_chosen is not None:
            self.on_chosen("label", dict(
                serving_mode=d["mode"],
                serving_text=d["serving_text"],
                serving_weight=d["serving_weight"],
                serving_unit=d["serving_unit"],
                label_kcal=raw["kcal"],
                label_protein=raw["protein"],
                label_fat=raw["fat"],
                label_carbs=raw["carbs"],
                label_sodium=raw["sodium"],
                per100_kcal=p100["kcal"],
                per100_protein=p100["protein"],
                per100_fat=p100["fat"],
                per100_carbs=p100["carbs"],
                per100_sodium=p100["sodium"],
                basis=calc["basis"],
                grams_per_each=g_each,
            ))
            self.destroy()
            return
        self.app.db.set_item_label_nutrition(
            self.item["id"],
            serving_mode=d["mode"],
            serving_text=d["serving_text"],
            serving_weight=d["serving_weight"],
            serving_unit=d["serving_unit"],
            label_kcal=raw["kcal"],
            label_protein=raw["protein"],
            label_fat=raw["fat"],
            label_carbs=raw["carbs"],
            label_sodium=raw["sodium"],
            per100_kcal=p100["kcal"],
            per100_protein=p100["protein"],
            per100_fat=p100["fat"],
            per100_carbs=p100["carbs"],
            per100_sodium=p100["sodium"],
            basis=calc["basis"],
            grams_per_each=g_each,
        )
        self.destroy()
        self.screen.refresh(select_id=self.item["id"])


class USDAMatchDialog(tk.Toplevel):
    """Search the optional USDA SR Legacy add-on and assign a food match to an inventory item."""

    def __init__(self, screen, item, on_chosen=None):
        super().__init__(screen)
        self.screen = screen
        self.app = screen.app
        self.item = item
        self.on_chosen = on_chosen   # Inventory item window: keep the match until Save
        self._results = {}
        f = self.app.family
        self.title(f"Match USDA Food — {item['description']}")
        self.configure(bg=BG)

        if not nutrition.usda_available(self.app.db):
            self.geometry("520x210")
            body = tk.Frame(self, bg=BG, padx=18, pady=16)
            body.pack(fill="both", expand=True)
            tk.Label(body, text="Optional USDA add-on not installed",
                     font=(f, 13, "bold"), fg=CHARCOAL, bg=BG, anchor="w").pack(fill="x")
            tk.Label(
                body,
                text=(
                    "BrigadeOS runs without the USDA database, so nothing else is affected.\n\n"
                    "To search USDA SR Legacy (April 2018) foods here, place the optional "
                    "usda_sr_legacy.db file in ~/BrigadeOS/usda_sr_legacy.db or in the "
                    "app's addons/ folder, then reopen this box."
                ),
                font=(f, 10), fg=STEEL, bg=BG, justify="left", wraplength=470, anchor="w",
            ).pack(fill="x", pady=(10, 14))
            ttk.Button(body, text="Close", command=self.destroy,
                       style="Small.TButton", width=0).pack(side="right")
            self.bind("<Escape>", lambda _e: self.destroy())
            center_dialog(self, self.app)
            modal(self, self.app)
            return

        self.geometry("960x540")
        body = tk.Frame(self, bg=BG, padx=14, pady=12)
        body.pack(fill="both", expand=True)

        tk.Label(body, text=f"Item: {item['description']} ({item['area']}, unit: {item['unit']})",
                 font=(f, 11, "bold"), fg=CHARCOAL, bg=BG, anchor="w").pack(fill="x", pady=(0, 8))

        srow = tk.Frame(body, bg=BG)
        srow.pack(fill="x", pady=(0, 8))
        tk.Label(srow, text="Search USDA:", font=(f, 10), fg=CHARCOAL, bg=BG).pack(side="left")
        # The search box starts empty, so the window never opens on
        # "No matches found" for a full item name. The item name stays
        # visible in the window title and the "Item:" line above.
        self.q_var = tk.StringVar(value="")
        self.q_entry = tk.Entry(srow, textvariable=self.q_var, font=(f, 10),
                                width=40, relief="solid", bd=1)
        self.q_entry.pack(side="left", padx=(6, 8), fill="x", expand=True)
        ttk.Button(srow, text="Search", command=self.do_search,
                   style="Small.TButton", width=0).pack(side="left")
        self.q_entry.bind("<Return>", lambda _e: self.do_search())
        # Update the list as the user types, like the Nutrition screen search.
        # The Search button and Enter still work the same way.
        self.q_var.trace_add("write", lambda *_: self.do_search())

        # Bottom buttons first so table never pushes them off
        foot = tk.Frame(body, bg=BG)
        foot.pack(side="bottom", fill="x", pady=(10, 0))
        self.portion_lbl = tk.Label(foot, text="", font=(f, 9), fg=STEEL, bg=BG, anchor="w")
        self.portion_lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(foot, text="Cancel", command=self.destroy,
                   style="Small.TButton", width=0).pack(side="right")
        self.use_btn = ttk.Button(foot, text="Use This Food", command=self.use_selected,
                                  style="Small.TButton", width=0)
        self.use_btn.pack(side="right", padx=(0, 8))

        # Results table
        wrap = tk.Frame(body, bg=BG)
        wrap.pack(fill="both", expand=True)
        cols = [
            ("desc", "USDA Food (per 100 g)", 490, "w"),
            ("kcal", "Calories", 78, "e"),
            ("pro", "Protein g", 84, "e"),
            ("fat", "Fat g", 62, "e"),
            ("carb", "Carbs g", 74, "e"),
            ("sod", "Sodium mg", 96, "e"),
        ]
        self.tree = StripedTreeview(wrap, columns=[c[0] for c in cols],
                                    show="headings", selectmode="browse")
        for cid, heading, width, anchor in cols:
            self.tree.heading(cid, text=heading, anchor=anchor)
            self.tree.column(cid, width=width, minwidth=44, anchor=anchor,
                             stretch=(cid == "desc"))
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        # 0.3.30: on a narrow window the nutrient columns ran off the right edge with no
        # way to reach them. A side-to-side scroll bar shows only if they still do not fit.
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.tree.xview)

        def xset(first, last, hsb=hsb):
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()
            hsb.set(first, last)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=xset)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        hsb.grid_remove()
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        self.tree.hsb = hsb
        self.tree.bind("<Configure>", lambda _e: self.fit_columns(), add="+")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.tree.bind("<Double-1>", lambda _e: self.use_selected())

        self.bind("<Escape>", lambda _e: self.destroy())
        self.do_search()
        center_dialog(self, self.app)
        modal(self, self.app)

    def do_search(self):
        q = self.q_var.get().strip()
        # A blank box shows no foods (not the first 100 of the list).
        hits = nutrition.search_usda(q, self.app.db, limit=100) if q else []
        self._results = {h["fdc_id"]: h for h in hits}
        self.tree.delete(*self.tree.get_children())
        for idx, h in enumerate(hits, 1):
            tags = (ZEBRA_TAG,) if idx % 2 == 0 else ()
            self.tree.insert(
                "", "end", iid=str(h["fdc_id"]),
                values=(
                    nutrition.shorten_usda_display(h["description"], max_len=64),
                    nutrition.fmt_kcal(h["kcal"]),
                    nutrition.fmt_macro(h["protein"]),
                    nutrition.fmt_macro(h["fat"]),
                    nutrition.fmt_macro(h["carbs"]),
                    nutrition.fmt_sodium(h["sodium"]),
                ),
                tags=tags,
            )
        if hits:
            first = str(hits[0]["fdc_id"])
            self.tree.selection_set(first)
            self.tree.focus(first)
        self._on_select()

    def _on_select(self):
        sel = self.tree.selection()
        if not sel:
            self.use_btn.config(state="disabled")
            if not self.q_var.get().strip():
                self.portion_lbl.config(text="Type a few letters to search USDA foods.")
            else:
                self.portion_lbl.config(text="No matches found. Try fewer or simpler words.")
            return
        self.use_btn.config(state="normal")
        fid = int(sel[0])
        portions = nutrition.get_usda_portions(fid, self.app.db)
        g_each, g_ml = nutrition.infer_portion_weights(portions)
        basis = nutrition.default_basis_for_item(self.item, g_each, g_ml)
        if basis == "ea" and g_each:
            self.portion_lbl.config(text=f"Basis: per each ({g_each:.1f} g from USDA portion)")
        elif basis == "100mL" and g_ml:
            self.portion_lbl.config(text=f"Basis: per 100 mL ({g_ml:.2f} g/mL from USDA portion)")
        else:
            self.portion_lbl.config(text="Basis: per 100 g")

    def use_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        fid = int(sel[0])
        food = self._results.get(fid)
        if not food:
            return
        if nutrition.item_has_label(self.item):
            if not confirm(
                self, "Replace label numbers",
                f"'{self.item['description']}' currently uses nutrition entered from a label.\n\n"
                "Replace those label numbers with this USDA food?",
            ):
                return
        portions = nutrition.get_usda_portions(fid, self.app.db)
        g_each, g_ml = nutrition.infer_portion_weights(portions)
        basis = nutrition.default_basis_for_item(self.item, g_each, g_ml)
        if self.on_chosen is not None:
            self.on_chosen("usda", dict(
                fdc_id=food["fdc_id"],
                description=food["description"],
                kcal=food["kcal"],
                protein=food["protein"],
                fat=food["fat"],
                carbs=food["carbs"],
                sodium=food["sodium"],
                basis=basis,
                grams_per_each=g_each,
                grams_per_ml=g_ml,
            ))
            self.destroy()
            return
        self.app.db.set_item_nutrition(
            self.item["id"],
            food["fdc_id"],
            food["description"],
            food["kcal"],
            food["protein"],
            food["fat"],
            food["carbs"],
            food["sodium"],
            basis=basis,
            grams_per_each=g_each,
            grams_per_ml=g_ml,
        )
        self.destroy()
        self.screen.refresh(select_id=self.item["id"])
