# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""The Menu page: a la carte and Batch / Catering dishes, with sales and BCG classes."""
import tkinter as tk
from tkinter import messagebox, ttk

from . import menu, rules, units
from .ui_common import (parse_number, ALLERGEN_FG, BG, CHARCOAL, STEEL, StripedTreeview, confirm, hop_button,
                        keep_selection, restore_selection,
                        modal, money_text, row_menu, searchable_combo, set_heading)


CLASS_STYLE = {
    "Star": ("#1B5E20", "#E8F5E0"),
    "Plowhorse": ("#0D47A1", "#E3F0FF"),
    "Puzzle": ("#4A148C", "#F3E8FF"),
    "Dog": ("#B71C1C", "#FDECEC"),
}


def money(app, v, small=False):
    if v is None:
        return "—"
    return rules.format_money(v, app.db.currency(), small)


def pct_text(v):
    return f"{v:.1f}%" if v is not None else ""


def fmt_num(v):
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return units.fmt_input(v) if hasattr(units, "fmt_input") else str(v)


def parse_price(text):
    """The Menu Price box as plain number text ("" when blank). Currency signs are ignored.
    Thousands commas follow the friendly_number rule ("1,085" -> "1085"); a decimal comma
    ("4,00", "1,5", "1.085,50") raises ValueError with the friendly Menu price message."""
    from .db import friendly_number
    typed = (text or "").strip()
    cleaned = typed
    for sign in ("$", "£", "€", "₩", "¥"):
        cleaned = cleaned.replace(sign, "")
    cleaned = cleaned.strip()
    if not cleaned:
        return ""
    try:
        v = friendly_number("menu_price", cleaned)
    except ValueError as e:
        msg = str(e)
        if cleaned != typed:      # quote what was typed, currency sign included
            msg = msg.replace(f"You typed '{cleaned}'.", f"You typed '{typed}'.")
        raise ValueError(msg) from None
    return repr(v)


def main_choices(db, include_prep=False):
    """Combobox labels for a main recipe / inventory item (or a side, if prep is included)."""
    rows = []
    for r in db.list_recipes():
        if r.get("is_prep") and not include_prep:
            continue
        tag = "  [Batch]" if r.get("is_batch") else ""
        rows.append((f"Recipe: {r['name']}{tag}", "recipe", r["id"]))
    for it in db.list_items():
        rows.append((f"Item: {it['description']}", "item", it["id"]))
    return rows


def parse_choice(label, choices):
    for text, kind, rid in choices:
        if text == label:
            return kind, rid
    return None, None


class MenuScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        from .ui import HomeScreen, InventoryScreen
        from .ui_recipes import RecipeListScreen

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Menu", font=(app.family, 20, "bold"),
                 fg=CHARCOAL, bg=BG).pack(side="left", padx=16)
        ttk.Button(top, text="Enter Sales…", command=self.enter_sales).pack(side="left")
        # 0.3.13: the same quick hops as the other main screens
        for key in ("inventory", "recipes", "cost"):
            btn = hop_button(top, app, key)
            btn.pack(side="left", padx=(8, 0))
            setattr(self, f"{key}_btn", btn)
        # 0.3.13: Sales period sits on the tab row, right side, so the hop buttons
        # keep their room on a 1024-wide window (same layout as Inventory's allergen note).
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=12)
        self.period_label = tk.Label(self, text="", font=(app.family, 10), fg=STEEL, bg=BG)
        def _place_period(_e=None):
            if not self.nb.winfo_ismapped():
                return
            self.period_label.place(in_=self.nb, relx=1.0, x=-8, y=6, anchor="ne")
            self.period_label.lift()
        self._place_period = _place_period
        self.nb.bind("<Configure>", _place_period, add="+")
        self.nb.bind("<Map>", _place_period, add="+")
        self.bind("<Map>", _place_period, add="+")
        self.trees = {}
        ala = [("n", "#", 38, "e"),          # 0.3.16: row position only
               ("name", "Description", 200, "w"),
               ("allergens", "Allergens", 160, "w"),
               ("ep", "EP Cost", 86, "e"),
               ("price", "Menu Price", 90, "e"),
               ("pct", "Food Cost %", 90, "e"),
               ("margin", "Margin ($)", 86, "e"),
               ("sold", "Units Sold", 80, "e"),
               ("klass", "Class", 110, "w")]
        batch = [("n", "#", 38, "e"),
                 ("name", "Description", 220, "w"),
                 ("allergens", "Allergens", 180, "w"),
                 ("portions", "Portions", 80, "e"),
                 ("ep", "Batch Cost", 100, "e"),
                 ("price", "Selling Price", 100, "e"),
                 ("pct", "Cost %", 80, "e"),
                 ("margin", "Gross Profit", 100, "e")]
        for section in menu.SECTIONS:
            frame = tk.Frame(self.nb, bg=BG)
            self.nb.add(frame, text=section)
            cols = batch if section == menu.SECTION_BATCH else ala
            tree = StripedTreeview(frame, columns=[c[0] for c in cols], show="headings",
                                selectmode="browse")
            for k, t, w, a in cols:
                set_heading(tree, k, t, w, a, stretch=(k == "name"))
            tree.tag_configure("allergen", foreground=ALLERGEN_FG)
            for name, (fg, bg) in CLASS_STYLE.items():
                tree.tag_configure(f"class_{name}", foreground=fg, background=bg)
            tree.pack(fill="both", expand=True)
            tree.bind("<Double-1>", lambda e, s=section: self.edit())
            tree.bind("<Return>", lambda e: self.tree_for_tab().selection() and self.edit())
            # 0.3.14: Enter Sales... is on the right-click menu too (the top button stays)
            row_menu(tree, lambda iid: (
                [("Edit", self.edit), ("Delete", self.delete),
                 ("Enter Sales…", self.enter_sales)] if iid else
                [("Add Menu Item", self.add), ("Enter Sales…", self.enter_sales)]))
            self.trees[section] = tree
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh_summary())

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text="Add Menu Item", command=self.add).pack(side="left")
        ttk.Button(bar, text="Edit", command=self.edit).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete", command=self.delete).pack(side="left")
        self.summary = tk.Label(bar, text="", font=(app.family, 10), fg=STEEL, bg=BG)
        self.summary.pack(side="right")
        self.refresh()

    def current_section(self):
        idx = self.nb.index(self.nb.select())
        return menu.SECTIONS[idx]

    def tree_for_tab(self):
        return self.trees[self.current_section()]

    def selected_id(self):
        sel = self.tree_for_tab().selection()
        return int(sel[0]) if sel else None

    def period_id(self):
        return self.app.db.active_sales_period_id()

    def show_period(self):
        p = self.app.db.get_sales_period(self.period_id())
        text = f"Sales period: {p['name']}" if p else "Sales period: not set"
        self.period_label.config(text=text)
        if hasattr(self, "_place_period"):
            self._place_period()

    def refresh(self):
        kept = keep_selection(self.trees)
        self.show_period()
        pid = self.period_id()
        by_section = {s: [] for s in menu.SECTIONS}
        for it in self.app.db.list_menu_items():
            by_section[it["section"]].append(menu.row_for(self.app.db, it, pid))
        for section, rows in by_section.items():
            if section != menu.SECTION_BATCH:
                rows = menu.classify_category(rows)
            tree = self.trees[section]
            tree.delete(*tree.get_children())
            for n, r in enumerate(rows, 1):
                flag = ", ".join(r["allergens"])
                tags = []
                if r.get("class"):
                    tags.append(f"class_{r['class']}")
                elif flag:
                    tags.append("allergen")
                if section == menu.SECTION_BATCH:
                    values = (n, r["name"], flag, units.fmt(r["portions"]) if r["portions"] else "",
                              money(self.app, r["ep"]), money(self.app, r["price"]),
                              pct_text(r["food_cost_pct"]), money(self.app, r["margin"]))
                else:
                    sold = "" if r["units_sold"] is None else units.fmt(r["units_sold"])
                    values = (n, r["name"], flag, money(self.app, r["ep"]),
                              money(self.app, r["price"]), pct_text(r["food_cost_pct"]),
                              money(self.app, r["margin"]), sold, r["class"] or "")
                tree.insert("", "end", iid=str(r["id"]), tags=tuple(tags), values=values)
        restore_selection(self.trees, kept)      # 0.3.15: keep the edited row highlighted
        self._rows = by_section
        self.refresh_summary()

    def refresh_summary(self):
        section = self.current_section()
        rows = getattr(self, "_rows", {}).get(section, [])
        self.summary.config(text=menu.tab_summary(
            rows, batch=(section == menu.SECTION_BATCH), cur=self.app.db.currency()))

    def add(self):
        MenuItemDialog(self.app, None, self.current_section(), self.refresh)

    def edit(self):
        mid = self.selected_id()
        if not mid:
            return
        item = self.app.db.get_menu_item(mid)
        if item:
            MenuItemDialog(self.app, item, item["section"], self.refresh)

    def delete(self):
        mid = self.selected_id()
        if not mid:
            return
        item = self.app.db.get_menu_item(mid)
        if not item:
            return
        if not confirm(self, "Delete Menu Item",
                       f"Delete “{item['name']}” from the menu? Sales figures for this "
                       "item go with it."):
            return
        self.app.db.delete_menu_item(mid)
        self.refresh()

    def enter_sales(self):
        EnterSalesDialog(self.app, self.refresh)


class MenuItemDialog(tk.Toplevel):
    def __init__(self, app, item, section, on_saved):
        super().__init__(app)
        self.app, self.item, self.on_saved = app, item, on_saved
        self.mid = item["id"] if item else None
        self.title("Edit Menu Item" if item else "Add Menu Item")
        self.configure(bg=BG, padx=22, pady=16)
        self.resizable(False, False)
        f = app.family
        start_section = item["section"] if item else (section or "Mains")
        self.name_var = tk.StringVar(value=item["name"] if item else "")
        self.section_var = tk.StringVar(value=start_section)
        self.price_var = tk.StringVar(
            value=money_text(item["menu_price"], app.db.currency()) if item and item.get("menu_price")
            else "")
        self.extra_var = tk.StringVar(value=item.get("extra_allergens") or "" if item else "")
        self.main_var = tk.StringVar(value="")
        self.sides = list(app.db.list_menu_sides(self.mid)) if self.mid else []
        self.main_opts = main_choices(app.db, include_prep=False)
        self.side_opts = main_choices(app.db, include_prep=True)

        if item:
            self.main_var.set(self._label_for(item.get("recipe_id"), item.get("item_id")))

        # 0.3.14: pick the Main Recipe / Item first; the Menu Name fills in from it (and can
        # still be changed).
        tk.Label(self, text="Main Recipe / Item", bg=BG, fg=CHARCOAL, font=(f, 11)).grid(
            row=0, column=0, sticky="w")
        self.main_cb = searchable_combo(self, self.main_var,
                                        [c[0] for c in self.main_opts], width=40)
        self.main_cb.grid(row=0, column=1, columnspan=3, sticky="we", pady=3)
        tk.Label(self, text="Menu Name", bg=BG, fg=CHARCOAL, font=(f, 11)).grid(
            row=1, column=0, sticky="w")
        name_e = ttk.Entry(self, textvariable=self.name_var, width=36, font=(f, 11))
        name_e.grid(row=1, column=1, columnspan=3, sticky="we", pady=3)
        self.name_entry = name_e
        self._auto_name = self.name_var.get() if not item else None
        tk.Label(self, text="Menu Section", bg=BG, fg=CHARCOAL, font=(f, 11)).grid(
            row=2, column=0, sticky="w")
        self.section_cb = ttk.Combobox(self, textvariable=self.section_var, values=menu.SECTIONS,
                                       state="readonly", width=24)
        self.section_cb.grid(row=2, column=1, sticky="w", pady=3)

        tk.Label(self, text="Included Sides / Add-ons", bg=BG, fg=CHARCOAL,
                 font=(f, 11, "bold")).grid(row=3, column=0, columnspan=4, sticky="w",
                                            pady=(10, 2))
        self.sides_tree = ttk.Treeview(self, columns=("desc", "qty"), show="headings",
                                       height=4, selectmode="browse")
        set_heading(self.sides_tree, "desc", "Side", 320, "w", stretch=True)
        set_heading(self.sides_tree, "qty", "Amount", 120, "e")
        self.sides_tree.grid(row=4, column=0, columnspan=4, sticky="we")
        sbar = tk.Frame(self, bg=BG)
        sbar.grid(row=5, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Button(sbar, text="Add Side", command=self.add_side).pack(side="left")
        ttk.Button(sbar, text="Remove", command=self.remove_side).pack(side="left", padx=8)

        tk.Label(self, text="Allergens (auto, plus any extras)", bg=BG, fg=CHARCOAL,
                 font=(f, 11)).grid(row=6, column=0, columnspan=4, sticky="w", pady=(10, 0))
        self.allergen_auto = tk.Label(self, text="", bg=BG, fg=ALLERGEN_FG, font=(f, 11),
                                      wraplength=520, justify="left")
        self.allergen_auto.grid(row=7, column=0, columnspan=4, sticky="w")
        extra_row = tk.Frame(self, bg=BG)
        extra_row.grid(row=8, column=0, columnspan=4, sticky="we", pady=(2, 0))
        tk.Label(extra_row, text="Extras", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(side="left")
        ttk.Entry(extra_row, textvariable=self.extra_var, width=36).pack(side="left", padx=8)
        big = ttk.Menubutton(extra_row, text="Big 9 ▾")
        big.pack(side="left")
        self._big_menu = tk.Menu(big, tearoff=0)
        big["menu"] = self._big_menu
        self._big_vars = {}
        for name in rules.BIG_9:
            var = tk.BooleanVar(value=False)
            self._big_vars[name] = var
            self._big_menu.add_checkbutton(label=name, variable=var,
                                           command=lambda n=name: self._toggle_big(n))

        self.price_label = tk.Label(self, text="Menu Price", bg=BG, fg=CHARCOAL, font=(f, 11))
        self.price_label.grid(row=9, column=0, sticky="w", pady=(10, 0))
        ttk.Entry(self, textvariable=self.price_var, width=14).grid(
            row=9, column=1, sticky="w", pady=(10, 0))
        # 0.3.13: why the price moves with the Cost Card, or why it does not
        self.price_note = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10),
                                   wraplength=520, justify="left", anchor="w")
        self.price_note.grid(row=10, column=0, columnspan=4, sticky="w")

        self.preview = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10),
                                wraplength=520, justify="left")
        self.preview.grid(row=11, column=0, columnspan=4, sticky="w", pady=(8, 4))

        btns = tk.Frame(self, bg=BG)
        btns.grid(row=12, column=0, columnspan=4, sticky="e", pady=(8, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self.save).pack(side="right", padx=8)

        self.section_var.trace_add("write", lambda *_: self._on_section())
        self.main_var.trace_add("write", lambda *_: self._on_main())
        self.price_var.trace_add("write", lambda *_: self.refresh_preview())
        self.extra_var.trace_add("write", lambda *_: self.refresh_preview())
        self._syncing = False
        self._refresh_sides()
        self._on_section()
        self.refresh_preview()
        self.columnconfigure(1, weight=1)
        modal(self, app)

    def _label_for(self, recipe_id, item_id):
        for text, kind, rid in self.main_opts:
            if kind == "recipe" and recipe_id == rid:
                return text
            if kind == "item" and item_id == rid:
                return text
        return ""

    def _side_label(self, side):
        if side.get("recipe_id"):
            rec = self.app.db.get_recipe(side["recipe_id"])
            name = rec["name"] if rec else "Recipe"
            kind = "Recipe"
        elif side.get("item_id"):
            it = self.app.db.get_item(side["item_id"])
            name = it["description"] if it else "Item"
            kind = "Item"
        else:
            return "—"
        amt, unit = side.get("amount"), side.get("unit")
        if amt:
            qty = f"{units.fmt(amt)} {unit or ''}".strip()
        elif kind == "Recipe":
            qty = "1 portion"
        else:
            qty = ""
        return f"{kind}: {name}", qty

    def _refresh_sides(self):
        self.sides_tree.delete(*self.sides_tree.get_children())
        for i, side in enumerate(self.sides):
            desc, qty = self._side_label(side)
            self.sides_tree.insert("", "end", iid=str(i), values=(desc, qty))

    def _toggle_big(self, name):
        have = rules.split_allergens(self.extra_var.get())
        if self._big_vars[name].get():
            if name not in have:
                have.append(name)
        else:
            have = [a for a in have if a != name]
        self.extra_var.set(rules.join_allergens(have))

    def _sync_big(self):
        have = set(rules.split_allergens(self.extra_var.get()))
        for name, var in self._big_vars.items():
            var.set(name in have)

    def _on_section(self):
        if menu.is_batch_section(self.section_var.get()):
            self.price_label.config(text="Selling Price")
        else:
            self.price_label.config(text="Menu Price")
        self.refresh_preview()

    def _on_main(self):
        if self._syncing:
            return
        kind, rid = parse_choice(self.main_var.get(), self.main_opts)
        if kind == "recipe" and rid:
            rec = self.app.db.get_recipe(rid)
            if rec:
                if not self.mid and rec.get("is_batch"):
                    if self.section_var.get() != menu.SECTION_BATCH:
                        self._syncing = True
                        self.section_var.set(menu.SECTION_BATCH)
                        self._syncing = False
                if self._name_is_auto() and rec.get("name"):
                    self._set_auto_name(rec["name"])
                if not self.price_var.get().strip() and rec.get("menu_price"):
                    self.price_var.set(money_text(rec["menu_price"], self.app.db.currency()))
        elif kind == "item" and rid and self._name_is_auto():
            it = self.app.db.get_item(rid)
            if it and it.get("description"):
                self._set_auto_name(it["description"])
        self.refresh_preview()

    def _name_is_auto(self):
        """True while the Menu Name is blank or still the name filled in from the main pick
        (a name typed by hand is never replaced)."""
        cur = self.name_var.get().strip()
        return not cur or (self._auto_name is not None and cur == self._auto_name.strip())

    def _set_auto_name(self, name):
        self._auto_name = name
        self.name_var.set(name)

    def draft(self):
        kind, rid = parse_choice(self.main_var.get(), self.main_opts)
        try:
            price_raw = parse_price(self.price_var.get())
        except ValueError:
            price_raw = ""          # preview only; save() refuses a price that is not a number
        try:
            price = float(price_raw) if price_raw else None
        except ValueError:
            price = None
        return {
            "id": self.mid,
            "name": self.name_var.get().strip(),
            "section": self.section_var.get(),
            "recipe_id": rid if kind == "recipe" else None,
            "item_id": rid if kind == "item" else None,
            "menu_price": price,
            "extra_allergens": self.extra_var.get(),
            "sides": self.sides,
        }

    def refresh_preview(self):
        self._sync_big()
        d = self.draft()
        flags = menu.rolled_allergens(self.app.db, d)
        self.allergen_auto.config(text="Contains: " + ", ".join(flags) if flags else "Contains: —")
        self.preview.config(text=menu.preview_text(self.app.db, d, self.app.db.currency()))
        self.price_note.config(text=menu.price_sync_note(d))

    def add_side(self):
        SideDialog(self, self.app, self._side_added)

    def _side_added(self, side):
        self.sides.append(side)
        self._refresh_sides()
        self.refresh_preview()

    def remove_side(self):
        sel = self.sides_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        del self.sides[idx]
        self._refresh_sides()
        self.refresh_preview()

    def save(self):
        d = self.draft()
        if not d["name"]:
            messagebox.showerror("Menu Item", "Please enter a menu name.", parent=self)
            return
        if d["section"] not in menu.SECTIONS:
            messagebox.showerror("Menu Item", "Pick a menu section from the list.", parent=self)
            return
        if not d["recipe_id"] and not d["item_id"]:
            messagebox.showerror("Menu Item", "Pick a main recipe or an inventory item.",
                                 parent=self)
            return
        try:
            # A price that is not a number (like a decimal comma, "12,50") is refused here,
            # before anything is written, instead of being saved as no price.
            parse_price(self.price_var.get())
        except ValueError as err:
            messagebox.showerror("Menu Item", str(err), parent=self)
            return
        fields = {k: d[k] for k in ("name", "section", "recipe_id", "item_id",
                                    "extra_allergens")}
        try:
            # The price is saved LAST, after the sides: a Menu item with no sides passes its
            # price to the Cost Card; one with sides keeps it to itself.
            if self.mid:
                self.app.db.update_menu_item(self.mid, **fields)
                mid = self.mid
                for s in self.app.db.list_menu_sides(mid):
                    self.app.db.delete_menu_side(s["id"])
            else:
                mid = self.app.db.add_menu_item(**fields)
            for s in self.sides:
                self.app.db.add_menu_side(mid, recipe_id=s.get("recipe_id"),
                                          item_id=s.get("item_id"),
                                          amount=s.get("amount"), unit=s.get("unit") or "")
            self.app.db.update_menu_item(mid, menu_price=d["menu_price"])
        except ValueError as err:
            messagebox.showerror("Menu Item", str(err), parent=self)
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class SideDialog(tk.Toplevel):
    def __init__(self, parent, app, on_added):
        super().__init__(parent)
        self.app, self.on_added = app, on_added
        self.opts = main_choices(app.db, include_prep=True)
        self.title("Add Side")
        self.configure(bg=BG, padx=18, pady=14)
        self.resizable(False, False)
        f = app.family
        self.choice = tk.StringVar()
        self.amt = tk.StringVar()
        self.unit = tk.StringVar()
        tk.Label(self, text="Cost Card or Inventory item", bg=BG, fg=CHARCOAL,
                 font=(f, 11)).pack(anchor="w")
        searchable_combo(self, self.choice, [c[0] for c in self.opts], width=40).pack(
            anchor="w", pady=(0, 8))
        row = tk.Frame(self, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text="Amount (blank = 1 portion of a recipe)", bg=BG, fg=CHARCOAL,
                 font=(f, 11)).pack(side="left")
        ttk.Entry(row, textvariable=self.amt, width=8).pack(side="left", padx=6)
        ttk.Entry(row, textvariable=self.unit, width=8).pack(side="left")
        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Add", command=self.save).pack(side="right", padx=8)
        modal(self, app)

    def save(self):
        kind, rid = parse_choice(self.choice.get(), self.opts)
        if not kind:
            messagebox.showerror("Add Side", "Pick a Cost Card or an inventory item.",
                                 parent=self)
            return
        amt_raw = (self.amt.get() or "").strip()
        try:
            amount = parse_number(amt_raw) if amt_raw else None
        except ValueError:
            messagebox.showerror("Add Side", "Amount must be a number.", parent=self)
            return
        side = {"recipe_id": rid if kind == "recipe" else None,
                "item_id": rid if kind == "item" else None,
                "amount": amount, "unit": (self.unit.get() or "").strip()}
        if self.on_added:
            self.on_added(side)
        self.destroy()


class EnterSalesDialog(tk.Toplevel):
    def __init__(self, app, on_saved):
        super().__init__(app)
        self.app, self.on_saved = app, on_saved
        self.title("Enter Sales")
        self.configure(bg=BG, padx=20, pady=16)
        self.resizable(True, True)
        f = app.family
        periods = self.app.db.list_sales_periods()
        names = [p["name"] for p in periods]
        active = self.app.db.get_sales_period(self.app.db.active_sales_period_id())
        self.period_var = tk.StringVar(value=active["name"] if active else "")
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text="Sales period", bg=BG, fg=CHARCOAL, font=(f, 11)).pack(side="left")
        self.period_cb = searchable_combo(top, self.period_var, names, width=24)
        self.period_cb.pack(side="left", padx=8)
        tk.Label(top, text="Type a name (Dec 2026) or pick one already saved.",
                 bg=BG, fg=STEEL, font=(f, 10)).pack(side="left")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=10)
        self.entries = {}  # menu_item_id -> StringVar
        pid = self.app.db.active_sales_period_id()
        for section in menu.SECTIONS_ALA:
            frame = tk.Frame(self.nb, bg=BG)
            self.nb.add(frame, text=section)
            canvas = tk.Canvas(frame, bg=BG, highlightthickness=0, height=280)
            scroll = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
            inner = tk.Frame(canvas, bg=BG)
            inner.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
            canvas.create_window((0, 0), window=inner, anchor="nw")
            canvas.configure(yscrollcommand=scroll.set)
            canvas.pack(side="left", fill="both", expand=True)
            scroll.pack(side="right", fill="y")
            items = self.app.db.list_menu_items(section)
            if not items:
                tk.Label(inner, text="No menu items in this section yet.", bg=BG,
                         fg=STEEL, font=(f, 10)).pack(anchor="w", pady=8)
                continue
            hdr = tk.Frame(inner, bg=BG)
            hdr.pack(fill="x")
            tk.Label(hdr, text="Description", bg=BG, fg=CHARCOAL,
                     font=(f, 10, "bold"), width=32, anchor="w").pack(side="left")
            tk.Label(hdr, text="Units Sold", bg=BG, fg=CHARCOAL,
                     font=(f, 10, "bold"), width=12, anchor="e").pack(side="left")
            for it in items:
                row = tk.Frame(inner, bg=BG)
                row.pack(fill="x", pady=2)
                tk.Label(row, text=it["name"], bg=BG, fg=CHARCOAL, font=(f, 11),
                         width=32, anchor="w").pack(side="left")
                sold = self.app.db.get_units_sold(pid, it["id"]) if pid else None
                var = tk.StringVar(value="" if sold is None else fmt_num(sold))
                self.entries[it["id"]] = var
                ttk.Entry(row, textvariable=var, width=10, justify="right").pack(side="left")

        self.period_var.trace_add("write", lambda *_: self._load_period())
        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self.save).pack(side="right", padx=8)
        modal(self, app)

    def _period_id_for_name(self, name, create=False):
        name = (name or "").strip()
        if not name:
            return None
        for p in self.app.db.list_sales_periods():
            if p["name"] == name:
                return p["id"]
        if create:
            return self.app.db.add_sales_period(name)
        return None

    def _load_period(self):
        pid = self._period_id_for_name(self.period_var.get(), create=False)
        for mid, var in self.entries.items():
            sold = self.app.db.get_units_sold(pid, mid) if pid else None
            var.set("" if sold is None else fmt_num(sold))

    def save(self):
        name = (self.period_var.get() or "").strip()
        if not name:
            messagebox.showerror("Enter Sales",
                                 "Please enter a sales period name, like Dec 2026.",
                                 parent=self)
            return
        try:
            parsed = {}
            for mid, var in self.entries.items():
                raw = (var.get() or "").strip()
                if raw:
                    v = parse_number(raw)
                    if v < 0:
                        raise ValueError("Units sold cannot be negative.")
                    parsed[mid] = v
                else:
                    parsed[mid] = 0
            pid = self._period_id_for_name(name, create=True)
            for mid, units_sold in parsed.items():
                self.app.db.set_units_sold(pid, mid, units_sold)
            self.app.db.set_active_sales_period(pid)
        except ValueError as err:
            messagebox.showerror("Enter Sales", str(err), parent=self)
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()
