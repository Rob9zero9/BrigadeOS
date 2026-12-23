# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Nutrition screen and USDA SR Legacy food matcher (0.3.25-beta)."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import nutrition, rules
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
    """Inventory nutrition table: match purchased items to USDA SR Legacy, or open prep recipes."""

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
        tk.Label(bar, text="Inventory item or USDA food", font=(f, 9), fg=STEEL,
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
        tk.Label(notes, text="* Not linked yet: blank is not zero.",
                 font=(f, 9), fg=LOW_FG, bg=BG, anchor="w").pack(fill="x")
        tk.Label(notes, text="House-Made items get their nutrition from their prep recipe.",
                 font=(f, 9), fg=STEEL, bg=BG, anchor="w").pack(fill="x")
        tk.Label(
            notes,
            text="Pick a row. Click Open Prep Recipe › for a House-Made item, or Match or Change USDA Food… for a purchased item.",
            font=(f, 9), fg=STEEL, bg=BG, anchor="w",
        ).pack(fill="x")

        # Action bar above footer notes
        actions = tk.Frame(self, bg=BG)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        self.primary_btn = ttk.Button(
            actions, text="Match or Change USDA Food…",
            command=self.on_primary, style="Small.TButton",
        )
        self.primary_btn.pack(side="left", padx=(0, 8))
        self.clear_btn = ttk.Button(
            actions, text="Clear Link",
            command=self.on_clear, style="Small.TButton", width=0,
        )
        self.clear_btn.pack(side="left")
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
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._sync_buttons())
        self.tree.bind("<Double-1>", lambda _e: self.on_primary())
        self.tree.bind("<Return>", lambda _e: self.on_primary())
        row_menu(self.tree, self._context_menu_entries)

        self.refresh()
        focus_list(self.tree)

    def go_home(self):
        from .ui import HomeScreen
        self.app.show(HomeScreen)

    def go_inventory(self):
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    def set_filter(self, mode):
        self.filter_mode = mode
        self.refresh()

    def _context_menu_entries(self):
        item, info = self._selected()
        if not item:
            return []
        if info["is_prep_linked"]:
            return [("Open Prep Recipe ›", self.on_primary)]
        entries = [("Match or Change USDA Food…", self.on_primary)]
        if info["status"] == "linked":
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
        n_prep = sum(1 for info in self._info_by_id.values() if info["is_prep_linked"])
        n_unlinked = sum(1 for info in self._info_by_id.values() if info["status"] == "unlinked")

        all_prefix = "• " if self.filter_mode == "all" else ""
        unl_prefix = "• " if self.filter_mode == "unlinked" else ""
        self.all_btn.config(text=f"{all_prefix}All items ({n_all})")
        self.unlinked_btn.config(text=f"{unl_prefix}Not linked yet ({n_unlinked})")
        self.summary_lbl.config(
            text=f"{n_linked} linked · {n_prep} from prep recipe · {n_unlinked} not linked yet"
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
                    kcal = nutrition.fmt_kcal(vals["kcal"])
                    pro = nutrition.fmt_macro(vals["protein"])
                    fat = nutrition.fmt_macro(vals["fat"])
                    carb = nutrition.fmt_macro(vals["carbs"])
                    sod = nutrition.fmt_sodium(vals["sodium"])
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
            self.primary_btn.config(text="Match or Change USDA Food…", state="disabled")
            self.clear_btn.config(state="disabled")
            return
        if info["is_prep_linked"]:
            self.primary_btn.config(text="Open Prep Recipe ›", state="normal")
            self.clear_btn.config(state="disabled")
        else:
            self.primary_btn.config(text="Match or Change USDA Food…", state="normal")
            self.clear_btn.config(state="normal" if info["status"] == "linked" else "disabled")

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

    def on_clear(self):
        item, info = self._selected()
        if not item or not info:
            return
        if info["is_prep_linked"] or info["status"] != "linked":
            return
        if not confirm(
            self, "Clear nutrition link",
            f"Clear the USDA food link for '{item['description']}'?\n\n"
            "Its nutrition numbers will go back to blank (not zero).",
        ):
            return
        self.app.db.clear_item_nutrition(item["id"])
        self.refresh(select_id=item["id"])


class USDAMatchDialog(tk.Toplevel):
    """Search the optional USDA SR Legacy add-on and assign a food match to an inventory item."""

    def __init__(self, screen, item):
        super().__init__(screen)
        self.screen = screen
        self.app = screen.app
        self.item = item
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
        initial_q = (item["description"] or "").strip()
        if initial_q.lower().startswith("sample "):
            initial_q = initial_q[7:].strip()
        self.q_var = tk.StringVar(value=initial_q)
        self.q_entry = tk.Entry(srow, textvariable=self.q_var, font=(f, 10),
                                width=40, relief="solid", bd=1)
        self.q_entry.pack(side="left", padx=(6, 8), fill="x", expand=True)
        ttk.Button(srow, text="Search", command=self.do_search,
                   style="Small.TButton", width=0).pack(side="left")
        self.q_entry.bind("<Return>", lambda _e: self.do_search())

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
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._on_select())
        self.tree.bind("<Double-1>", lambda _e: self.use_selected())

        self.bind("<Escape>", lambda _e: self.destroy())
        self.do_search()
        center_dialog(self, self.app)
        modal(self, self.app)

    def do_search(self):
        q = self.q_var.get().strip()
        hits = nutrition.search_usda(q, self.app.db, limit=100)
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
        portions = nutrition.get_usda_portions(fid, self.app.db)
        g_each, g_ml = nutrition.infer_portion_weights(portions)
        basis = nutrition.default_basis_for_item(self.item, g_each, g_ml)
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
