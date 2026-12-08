# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Recipe Manager and Cost Cards: one dish record, two views (step 2)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import costing, pdf, purchase, rules, units
from .labels import title_case  # noqa: F401
from .ui_common import set_heading  # noqa: F401
from .ui_common import (parse_number, ALLERGEN_FG, BG, CHARCOAL, LOW_BG, LOW_FG, STEEL, StripedTreeview,
                        confirm, hop_button,
                        focus_list, keep_selection, modal, money_text, release_grab,
                        restore_grab, restore_selection,
                        searchable_combo, unit_combo)
from .ui_common import RIGHT_CLICK, build_menu, order_entries, row_menu


MAIN_HINT = "Selects the ingredient you scale by"


def button_width(text):
    """0.3.8: a minimum width (negative in ttk) of the whole label plus one, so a button is
    never cut short ('Add Uncosted Lin' in 0.3.7). It can still grow to fit."""
    return -(len(text) + 1)

# Batch yield is a weight or a volume (a House-Made item is costed per kg or per L).
YIELD_UNITS = units.WEIGHT_UNITS + units.VOLUME_UNITS


def money(app, v, small=False):
    if v is None:
        return "—"
    return rules.format_money(v, app.db.currency(), small)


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
        # Cost Cards talk about dishes; the Recipe Manager talks about recipes.
        self.noun = "dish" if view == "cost" else "recipe"
        tk.Label(top, text="Cost Cards" if view == "cost" else "Recipe Manager",
                 font=(app.family, 20, "bold"), fg=CHARCOAL, bg=BG).pack(side="left", padx=8)
        ttk.Button(top, text="Inventory ›", command=self.show_inventory).pack(side="left")
        # 0.3.12: toggle between the two list views, next to Inventory ›
        # 0.3.13: and Menu › after it, so every main screen can hop to the others
        hop = "Recipes ›" if view == "cost" else "Cost Cards ›"
        self.hop_btn = ttk.Button(top, text=hop, command=self.show_other_list)
        self.hop_btn.pack(side="left", padx=(8, 0))
        self.menu_btn = hop_button(top, app, "menu")
        self.menu_btn.pack(side="left", padx=(8, 0))
        # 0.3.13: quick search. The whole list stays; the blue highlight jumps to the match.
        srow = tk.Frame(self, bg=BG)
        srow.pack(fill="x", pady=(10, 0))
        tk.Label(srow, text="Search:", font=(app.family, 11), fg=CHARCOAL, bg=BG).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(srow, textvariable=self.search_var, width=32)
        self.search_entry.pack(side="left", padx=(8, 8))
        tk.Label(srow, text="Type a name; press Enter to open it.", font=(app.family, 10),
                 fg=STEEL, bg=BG).pack(side="left")
        # 0.3.13: the helper line moved down here so the header never clips it at 1024 wide
        tk.Label(srow, text="Each dish is one record: a Cost Card and a Recipe.",
                 font=(app.family, 10), fg=STEEL, bg=BG).pack(side="right")
        self.search_var.trace_add("write", lambda *a: self.jump_to_match())
        self.search_entry.bind("<Return>", self.open_match)
        self.search_entry.bind("<Down>", lambda e: (self.focus_list(), "break")[1])
        cols = [("name", self.noun.capitalize(), 240, "w"), ("station", "Station", 140, "w"),
                ("portions", "Portions", 80, "e"), ("portion", "Portion cost", 110, "e"),
                ("sell", "Selling price", 110, "e"), ("flag", "Allergens", 250, "w")]
        self.tree = StripedTreeview(self, columns=[c[0] for c in cols], show="headings",
                                 selectmode="browse")
        for k, t, w, a in cols:
            set_heading(self.tree, k, t, w, a, stretch=(k == "name"))
        self.tree.tag_configure("allergen", foreground=ALLERGEN_FG)
        # 0.3.14: Prep / Sub-Recipe and House-Made (linked to an inventory item) rows are in
        # italics; with an allergen they are amber italics.
        self.tree.tag_configure("prep", font=(app.family, 10, "italic"))
        self.tree.pack(fill="both", expand=True, pady=(8, 12))
        self.tree.bind("<Double-1>", lambda e: self.open())
        self.tree.bind("<Return>", lambda e: self.tree.selection() and self.open())
        row_menu(self.tree, lambda iid: (
            [("Edit", self.open), ("Delete", self.delete), None,
             (title_case(f"New {self.noun}"), self.new)] if iid else
            [(title_case(f"New {self.noun}"), self.new)]))
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text=title_case(f"New {self.noun}"), command=self.new).pack(side="left")
        ttk.Button(bar, text="Open", command=self.open).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete", command=self.delete).pack(side="left")
        self.legend = tk.Label(bar, text="Italics = Prep / House-Made",
                               font=(app.family, 10, "italic"), fg=STEEL, bg=BG)
        self.legend.pack(side="right")
        self.refresh()
        self.after_idle(self._focus_search)

    def _focus_search(self):
        try:
            self.search_entry.focus_set()
        except tk.TclError:
            pass

    def find_match(self, query):
        """The row id of the first recipe whose name starts with the typed text, else the
        first that contains it (any case). None for a blank box or no match."""
        q = (query or "").strip().casefold()
        if not q:
            return None
        rows = [(iid, (self.tree.set(iid, "name") or "").casefold())
                for iid in self.tree.get_children()]
        for iid, name in rows:
            if name.startswith(q):
                return iid
        for iid, name in rows:
            if q in name:
                return iid
        return None

    def jump_to_match(self):
        """Move the blue highlight to the match. The list is never filtered."""
        iid = self.find_match(self.search_var.get())
        if iid is None:
            self.tree.selection_remove(*self.tree.selection())
            kids = self.tree.get_children()
            if kids and not (self.search_var.get() or "").strip():
                self.tree.selection_set(kids[0])          # a cleared box: back to the top row
                self.tree.focus(kids[0])
                self.tree.see(kids[0])
            return None
        self.tree.selection_set(iid)
        self.tree.focus(iid)
        self.tree.see(iid)
        return iid

    def open_match(self, _e=None):
        if self.find_match(self.search_var.get()) is None:
            return "break"
        self.jump_to_match()
        self.open()
        return "break"

    def focus_list(self):
        sel = self.tree.selection()
        if not sel and self.tree.get_children():
            self.tree.selection_set(self.tree.get_children()[0])
            self.tree.focus(self.tree.get_children()[0])
        self.tree.focus_set()

    def show_inventory(self):
        """Jump to Inventory (the same screen Home > Inventory opens)."""
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    def show_other_list(self):
        """Toggle Recipe Manager <-> Cost Cards, staying on the list."""
        other = "cost" if self.view == "recipe" else "recipe"
        self.app.show(RecipeListScreen, other)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        house = {i["recipe_id"] for i in self.app.db.list_items() if i.get("recipe_id")}
        for r in self.app.db.list_recipes():
            card = costing.cost_card(self.app.db, r["id"])
            flag = ", ".join(card["contains"])          # 0.3.9: "Milk, Wheat"
            tags = (("allergen",) if flag else ()) + \
                (("prep",) if r.get("is_prep") or r["id"] in house else ())
            self.tree.insert("", "end", iid=str(r["id"]), tags=tags,
                             values=(r["name"], r["station"] or "", units.fmt(r["portions"]),
                                     money(self.app, card["portion_cost"]),
                                     money(self.app, card["selling_price"]), flag))
        # 0.3.15: coming back from a dish with its ‹ button, that dish's row is selected
        last = getattr(self.app, "last_recipe_id", None)
        self.app.last_recipe_id = None
        if last is not None and self.tree.exists(str(last)):
            restore_selection({"list": self.tree}, {"list": str(last)})
        focus_list(self.tree)
        if hasattr(self, "search_var") and self.search_var.get().strip():
            self.jump_to_match()

    def new(self):
        name = simpledialog.askstring(title_case(f"New {self.noun}"), f"{self.noun.capitalize()} name:",
                                      parent=self)
        if name is None:
            return
        try:
            rid = self.app.db.add_recipe(name, default=f"New {self.noun}")
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.app.show(DishScreen, rid, self.view)

    def selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo(f"{self.noun.capitalize()}s",
                                f"Click a {self.noun} first.", parent=self)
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
        if confirm(self, f"Delete {self.noun}", f"Delete '{r['name']}' (both views)?\n"
                   f"This cannot be undone.{extra}"):
            self.app.db.delete_recipe(rid)
            self.refresh()


# ----------------------------------------------------------------------
class DishScreen(tk.Frame):
    def __init__(self, parent, app, recipe_id, view="recipe"):
        super().__init__(parent, bg=BG, padx=12, pady=12)
        self.app, self.rid, self.view = app, recipe_id, view
        self.system = tk.StringVar(value=app.db.display_system())   # 0.3.15: Settings
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        self.back_btn = ttk.Button(top, text="‹ Recipes",
                                   command=self.go_back,
                                   width=button_width("‹ Recipes"), style="Small.TButton")
        self.back_btn.pack(side="left")
        # 0.3.8: the right-hand buttons are packed first so a narrow window or a wide font
        # squeezes the name box, never "Scale…" or "Save PDF…"
        ttk.Button(top, text="Save PDF…", command=self.save_pdf, width=button_width("Save PDF…"),
                   style="Small.TButton").pack(side="right")
        ttk.Button(top, text="Print", command=self.print_view, width=button_width("Print"),
                   style="Small.TButton").pack(side="right", padx=4)
        ttk.Button(top, text="Scale…", command=lambda: ScaleDialog(self), width=button_width("Scale…"),
                   style="Small.TButton").pack(side="right")
        # 0.3.11: jump to Inventory to fix an ingredient price, packed left of Scale
        # so it stays next to Recipe and is never hidden by a long title.
        # 0.3.13: Menu › sits right of Inventory ›, packed first so Inventory stays next to Recipe
        self.menu_btn = hop_button(top, app, "menu", style="Small.TButton",
                                   width=0)
        self.menu_btn.pack(side="right", padx=(0, 4))
        self.inv_btn = ttk.Button(top, text="Inventory ›", command=self.show_inventory,
                                  style="Small.TButton", width=0)
        self.inv_btn.pack(side="right", padx=(0, 4))
        self.name_var = tk.StringVar(value=self.recipe["name"])
        self.view_btns = {}
        # Pack the view buttons on the right, just left of Inventory / Scale / Print /
        # Save PDF, so a long name never hides them.
        for key, label in (("recipe", "Recipe"), ("cost", "Cost Card")):
            b = ttk.Button(top, text=label, command=lambda k=key: self.switch(k),
                           width=0, style="Small.TButton")
            b.pack(side="right", padx=(6, 0) if key == "cost" else (0, 4))
            self.view_btns[key] = b
        # width 26 still fits names like "Okonomiyaki Sauce"; leftover space expands,
        # and the right-hand buttons keep their room on a 1024-wide window.
        name = tk.Entry(top, textvariable=self.name_var, font=(f, 18, "bold"), fg=CHARCOAL,
                        bg=BG, relief="flat", width=26, highlightthickness=1,
                        highlightbackground="#D5D9DD")
        name.pack(side="left", padx=6, fill="x", expand=True)
        self.name_box = name
        self.bind_save(name, "name", self.name_var)
        tools = tk.Frame(self, bg=BG)
        tools.pack(fill="x", pady=(6, 0))
        cb = ttk.Combobox(tools, textvariable=self.system, values=units.DISPLAY_SYSTEMS,
                          width=7, state="readonly")
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        tk.Label(tools, text="Show units (display only):", bg=BG, fg=STEEL,
                 font=(f, 10)).pack(side="right", padx=6)

        self.status = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(f, 10), anchor="w")
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, pady=(8, 0))
        self.status.pack(fill="x", side="bottom")
        self.switch(view)

    def go_back(self):
        self.app.last_recipe_id = self.rid
        self.app.show(RecipeListScreen, self.view)

    @property
    def recipe(self):
        return self.app.db.get_recipe(self.rid)

    # -- field auto-save --------------------------------------------------
    def bind_save(self, widget, field, var, numeric=False):
        def save(_e=None, live=False):
            val = var.get()
            if live:
                # 0.3.14: while typing, only a whole number is saved; a half-typed box
                # waits quietly (Enter or leaving the box still says what is wrong).
                from .db import friendly_number
                if not val.strip():
                    return
                try:
                    friendly_number(field, val)
                except ValueError:
                    return
            cur = self.recipe[field]
            if str(cur if cur is not None else "") == val or \
               (numeric and cur is not None and val and _same(cur, val)):
                return
            change = {field: val}
            # Fix after 0.3.9: the serving unit box shows "g" before it was ever saved. Typing a
            # serving size now saves the unit you see with it, so it is never left blank.
            if field == "serving_size" and val.strip() and \
               units.blank_unit(self.recipe.get("serving_unit")):
                shown = getattr(self, "unit_vars", {}).get("serving_unit")
                change["serving_unit"] = (shown.get() if shown else "") or "g"
            try:
                if field == "portions":
                    change["portions_is_manual"] = 1
                self.app.db.update_recipe(self.rid, **change)
                if field in ("serving_size", "serving_unit", "portions"):
                    purchase.sync_auto_portions(self.app.db, self.rid)
                self.status.config(text="")
            except ValueError as e:
                self.status.config(text=str(e))
                return
            self.refresh()
        widget.bind("<FocusOut>", save)
        widget.bind("<Return>", save)
        if isinstance(widget, ttk.Combobox):
            widget.bind("<<ComboboxSelected>>", save)
        elif numeric:
            self.live_recalc(widget, lambda: save(live=True))

    LIVE_DELAY_MS = 200

    def live_recalc(self, widget, fn):
        """0.3.14: the Cost Card and Recipe work the numbers out again ~200 ms after the
        last key (Portions, Serving Size, Q-factor %, COGS %, Menu Price, Batch Yield)."""
        def on_key(e=None):
            if e is not None and getattr(e, "keysym", "") in ("Tab", "ISO_Left_Tab", "Return",
                                                              "KP_Enter", "Escape", "Up", "Down"):
                return
            job = getattr(widget, "_live_job", None)
            if job:
                try:
                    widget.after_cancel(job)
                except tk.TclError:
                    pass
            def run():
                widget._live_job = None
                try:
                    if widget.winfo_exists():
                        fn()
                except tk.TclError:
                    pass
            widget._live_job = widget.after(self.LIVE_DELAY_MS, run)
        widget.bind("<KeyRelease>", on_key, add="+")

    def entry(self, parent, label, field, width=8, numeric=True, row=0, col=0, money=False):
        if money:       # a price box: the Settings currency symbol, and 2 decimals (9 -> 9.00)
            label = f"{label} ({self.app.db.currency() or ''})"
        tk.Label(parent, text=title_case(label), bg=BG, fg=CHARCOAL,
                 font=(self.app.family, 10)).grid(
            row=row, column=col, sticky="w", padx=(0, 4), pady=2)
        v = self.recipe[field]
        if money:
            var = tk.StringVar(value=money_text(v, self.app.db.currency()))
        else:
            var = tk.StringVar(value=units.fmt_input(v) if numeric and v is not None else (v or ""))
        e = ttk.Entry(parent, textvariable=var, width=width)
        e.grid(row=row, column=col + 1, sticky="w", padx=(0, 14), pady=2)
        self.bind_save(e, field, var, numeric)
        return e

    def combo(self, parent, field, values, row, col, default=None):
        saved = None if units.blank_unit(self.recipe[field]) else self.recipe[field]
        var = tk.StringVar(value=saved or default or "")
        cb = unit_combo(parent, var, values, width=6)
        cb.grid(row=row, column=col, sticky="w", padx=(0, 14))
        if not hasattr(self, "unit_vars"):
            self.unit_vars = {}
        self.unit_vars[field] = var
        self.bind_save(cb, field, var)
        return cb

    def yield_row(self, parent, row, col):
        """Batch yield amount + unit + automatic/typed indicator, same on both views."""
        tk.Label(parent, text=title_case("Batch yield"), bg=BG, fg=CHARCOAL,
                 font=(self.app.family, 10)).grid(row=row, column=col, sticky="w",
                                                  padx=(0, 4), pady=2)
        fr = tk.Frame(parent, bg=BG)
        # 0.3.14: more room after "automatic" before Hold At on the Recipe view
        fr.grid(row=row, column=col + 1, columnspan=2, sticky="w", pady=2, padx=(0, 26))
        amt, unit, src = costing.effective_yield(self.app.db, self.rid)
        self.yield_var = tk.StringVar(value=units.fmt_input(amt) if amt else "")
        self.yield_unit_var = tk.StringVar(value=unit or "g")
        top = tk.Frame(fr, bg=BG)
        top.pack(anchor="w")
        e = ttk.Entry(top, textvariable=self.yield_var, width=8)
        e.pack(side="left")
        cb = unit_combo(top, self.yield_unit_var, units.MASTER_UNITS, width=6)
        cb.pack(side="left", padx=(4, 4))
        self.yield_btn_host = top
        self.yield_auto_btn = None
        self.yield_mode = tk.Label(top, text="", bg=BG, fg=STEEL,
                                   font=(self.app.family, 9))
        # packed only when we need a short "automatic" hint? 0.3.11: no extra row;
        # the ↺ Auto button itself is the only indicator, and only when overridden.
        e.bind("<FocusOut>", self.save_yield)
        e.bind("<Return>", self.save_yield)
        self.live_recalc(e, lambda: self.save_yield(live=True))
        cb.bind("<<ComboboxSelected>>", self.on_yield_unit)
        self.show_yield_mode(src)
        self._yield_entry = e

    def show_yield_mode(self, src):
        if not hasattr(self, "yield_btn_host"):
            return
        if self.yield_auto_btn is not None:
            self.yield_auto_btn.destroy()
            self.yield_auto_btn = None
        if src == "typed":
            self.yield_mode.config(text="typed")
            self.yield_mode.pack_forget()
            self.yield_auto_btn = ttk.Button(self.yield_btn_host, text="↺ Auto",
                                             command=self.use_auto_yield, style="Small.TButton",
                                             width=6)
            self.yield_auto_btn.pack(side="left", padx=(4, 0))
        else:
            self.yield_mode.config(text="automatic")
            self.yield_mode.pack(side="left", padx=(6, 0))

    def use_auto_yield(self):
        unit = self.yield_unit_var.get() or "g"
        self.app.db.update_recipe(self.rid, yield_amount="", yield_unit=unit, yield_is_manual=0)
        self.status.config(text="")
        self.refresh()

    def refresh_yield(self):
        if not hasattr(self, "yield_var"):
            return
        # Don't overwrite the box the person is still typing in.
        try:
            if self.focus_get() is self._yield_entry:
                return
        except tk.TclError:
            pass
        amt, unit, src = costing.effective_yield(self.app.db, self.rid)
        shown = units.fmt_input(amt) if amt else ""
        if self.yield_var.get() != shown:
            self.yield_var.set(shown)
        if unit and self.yield_unit_var.get() != unit:
            self.yield_unit_var.set(unit)
        self.show_yield_mode(src)

    def save_yield(self, _e=None, live=False):
        from .db import friendly_number
        typed = self.yield_var.get().strip()
        unit = self.yield_unit_var.get() or "g"
        if live:
            try:
                if not typed or friendly_number("yield_amount", typed) <= 0:
                    return "break"
            except ValueError:
                return "break"
        if not typed:
            self.app.db.update_recipe(self.rid, yield_amount="", yield_unit=unit,
                                      yield_is_manual=0)
            self.status.config(text="")
            self.refresh()
            return "break"
        try:
            v = friendly_number("yield_amount", typed)
        except ValueError as e:
            self.status.config(text=str(e))
            return "break"
        if v <= 0:
            self.status.config(text="Batch yield must be more than 0.")
            return "break"
        auto_amt, auto_unit = costing.auto_yield(self.app.db, self.rid, unit)
        if auto_amt is not None and auto_unit == unit and abs(v - auto_amt) < 1e-6:
            self.app.db.update_recipe(self.rid, yield_amount="", yield_unit=unit,
                                      yield_is_manual=0)
        else:
            self.app.db.update_recipe(self.rid, yield_amount=v, yield_unit=unit,
                                      yield_is_manual=1)
        self.status.config(text="")
        self.refresh()
        return "break"

    def on_yield_unit(self, _e=None):
        unit = self.yield_unit_var.get() or "g"
        r = self.recipe
        if r.get("yield_is_manual") and r.get("yield_amount") and r.get("yield_unit"):
            try:
                v = units.convert(r["yield_amount"], r["yield_unit"], unit)
                self.app.db.update_recipe(self.rid, yield_amount=v, yield_unit=unit,
                                          yield_is_manual=1)
            except units.UnitError:
                # Keep the typed number, just change the unit (user is correcting it).
                self.app.db.update_recipe(self.rid, yield_unit=unit, yield_is_manual=1)
        else:
            self.app.db.update_recipe(self.rid, yield_unit=unit, yield_is_manual=0)
        self.refresh()

    # -- views ------------------------------------------------------------
    def portions_row(self, parent, row, col):
        """Portions box with ↺ Auto when the chef has typed their own count."""
        tk.Label(parent, text=title_case("Portions"), bg=BG, fg=CHARCOAL,
                 font=(self.app.family, 10)).grid(row=row, column=col, sticky="w",
                                                  padx=(0, 4), pady=2)
        fr = tk.Frame(parent, bg=BG)
        fr.grid(row=row, column=col + 1, sticky="w", pady=2)
        self.portions_var = tk.StringVar(value=units.fmt_input(self.recipe["portions"]))
        e = ttk.Entry(fr, textvariable=self.portions_var, width=8)
        e.pack(side="left")
        self.portions_btn_host = fr
        self.portions_auto_btn = None
        self.bind_save(e, "portions", self.portions_var, numeric=True)
        self._portions_entry = e
        self.show_portions_mode()

    def show_portions_mode(self):
        if not hasattr(self, "portions_btn_host"):
            return
        if getattr(self, "portions_auto_btn", None) is not None:
            self.portions_auto_btn.destroy()
            self.portions_auto_btn = None
        if self.recipe.get("portions_is_manual"):
            self.portions_auto_btn = ttk.Button(self.portions_btn_host, text="↺ Auto",
                                                command=self.use_auto_portions,
                                                style="Small.TButton", width=6)
            self.portions_auto_btn.pack(side="left", padx=(4, 0))

    def use_auto_portions(self):
        self.app.db.update_recipe(self.rid, portions_is_manual=0)
        purchase.sync_auto_portions(self.app.db, self.rid)
        self.status.config(text="")
        self.refresh()

    def flags_row(self, parent, row=2):
        """Prep and Batch / Catering are mutually exclusive checkboxes."""
        fr = tk.Frame(parent, bg=BG)
        fr.grid(row=row, column=0, columnspan=10, sticky="w", pady=(4, 0))
        self.prep_var = tk.BooleanVar(value=bool(self.recipe.get("is_prep")))
        self.batch_var = tk.BooleanVar(value=bool(self.recipe.get("is_batch")))
        ttk.Checkbutton(fr, text="Prep / Sub-Recipe (Not Sold Directly)",
                        variable=self.prep_var, command=self.toggle_prep).pack(side="left")
        ttk.Checkbutton(fr, text="Batch / Catering (Tray / Pan)",
                        variable=self.batch_var, command=self.toggle_batch).pack(
                            side="left", padx=(18, 0))

    def toggle_prep(self):
        if self.prep_var.get():
            self.batch_var.set(False)
            self.app.db.update_recipe(self.rid, is_prep=1, is_batch=0)
        else:
            self.app.db.update_recipe(self.rid, is_prep=0)
        self.refresh()

    def toggle_batch(self):
        if self.batch_var.get():
            self.prep_var.set(False)
            self.app.db.update_recipe(self.rid, is_batch=1, is_prep=0)
        else:
            self.app.db.update_recipe(self.rid, is_batch=0)
        self.refresh()

    def refresh_portions(self):
        if not hasattr(self, "portions_var"):
            return
        try:
            if self.focus_get() is getattr(self, "_portions_entry", None):
                return
        except tk.TclError:
            pass
        shown = units.fmt_input(self.recipe["portions"])
        if self.portions_var.get() != shown:
            self.portions_var.set(shown)
        self.show_portions_mode()

    def show_inventory(self):
        """Jump to Inventory to check or fix an ingredient price."""
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    def switch(self, view):
        self.view = view
        self.back_btn.configure(text="‹ Recipes")
        for k, b in self.view_btns.items():
            b.state(["pressed"] if k == view else ["!pressed"])
            b.configure(text=("● " if k == view else "") + ("Cost Card" if k == "cost" else "Recipe"))
        for w in self.body.winfo_children():
            w.destroy()
        (self.build_cost if view == "cost" else self.build_recipe)()
        self.refresh()
        focus_list(self.lines)

    def build_cost(self):
        f = self.app.family
        fields = tk.Frame(self.body, bg=BG)
        fields.pack(fill="x")
        self.portions_row(fields, row=0, col=0)
        self.serving_entry = self.entry(fields, "Serving size", "serving_size", row=0, col=2)
        self.serving_combo = self.combo(fields, "serving_unit", units.MASTER_UNITS, 0, 4, "g")
        self.serving_label = [w for w in fields.grid_slaves(row=0, column=2)][0]
        self.entry(fields, "Prepared by", "prepared_by", width=18, numeric=False, row=0, col=5)
        self.entry(fields, "Q-factor %", "q_factor_pct", row=1, col=0)
        self.cogs_entry = self.entry(fields, "COGS %", "cogs_pct", row=1, col=2)
        self.menu_entry = self.entry(fields, "Menu price", "menu_price", row=1, col=4, money=True)
        self.yield_row(fields, row=1, col=6)
        self.flags_row(fields, row=2)
        self.sell_field_widgets = [w for w in fields.grid_slaves()
                                   if int(w.grid_info().get("row", -1) or -1) == 1
                                   and int(w.grid_info().get("column", -1) or -1) in (2, 3, 4, 5)]

        mid = tk.Frame(self.body, bg=BG)
        mid.pack(fill="both", expand=True, pady=(10, 0))
        left = tk.Frame(mid, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        # 0.3.6: Title Case headers sized to fit, and the item's Yield % next to the Unit Cost.
        # Unit Cost is the EP cost: the AP price ÷ the Yield % (worked out in costing.py).
        cols = [("name", "Ingredient", 162, "w"), ("amount", "Amount", 80, "e"),
                ("yield", "Yield %", 64, "e"),
                ("ucost", "Unit Cost", 118, "e"), ("total", "Total Cost", 90, "e"),
                ("main", "Main Item", 72, "center")]
        # button bar first (packed to the bottom) so a long list never hides it
        bar = tk.Frame(left, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        self.contains_box = self.make_contains(left)        # 0.3.9
        self.lines = self.make_tree(left, cols, height=4)
        self.lines.tag_configure("text", foreground=STEEL)
        self.lines.bind("<Double-1>", self.dbl_line)
        self.lines.bind("<Return>", lambda e: self.lines.selection() and self.edit_line())
        row_menu(self.lines, self.line_menu_entries)
        # 0.3.15: two rows so Set Main Item has its gray hint on its right at 1024 wide
        bar1 = tk.Frame(bar, bg=BG)
        bar1.pack(fill="x")
        bar2 = tk.Frame(bar, bg=BG)
        bar2.pack(fill="x", pady=(8, 0))
        for text, cmd in (("Add Ingredient", self.add_costed), ("Edit", self.edit_line),
                          ("Remove", self.remove_line), ("Up", lambda: self.move_line(-1)),
                          ("Down", lambda: self.move_line(1))):
            ttk.Button(bar1, text=text, command=cmd, style="Small.TButton",
                       width=button_width(text)).pack(side="left", padx=(0, 6))
        ttk.Button(bar2, text="Set Main Item", command=self.set_main, style="Small.TButton",
                   width=button_width("Set Main Item")).pack(side="left", padx=(0, 8))
        # a small gray hint right of Set Main Item (Derrek, Dec 7)
        self.main_hint = tk.Label(bar2, text=MAIN_HINT, bg=BG, fg=STEEL, font=(f, 9),
                                  anchor="w")
        self.main_hint.pack(side="left")

        # 0.3.11: keep this panel narrow enough that Amount / Total Cost still
        # show on a 1024-wide window; long labels wrap instead of stretching the pane.
        right = tk.Frame(mid, bg="#FFFFFF", padx=12, pady=12, highlightthickness=1,
                         highlightbackground="#D5D9DD")
        right.pack(side="right", fill="y", padx=(10, 0))
        left.pack_forget()      # pack the list last: on a narrow window it shrinks, the
        left.pack(side="left", fill="both", expand=True)   # totals panel never gets cut off
        self.link_box = tk.Frame(right, bg="#FFFFFF")
        self.link_box.pack(fill="x", pady=(0, 10))
        self.prep_box = tk.Frame(right, bg="#FFF4D0", padx=8, pady=6)
        self.prep_totals = {}
        for key, label in (("batch", "Batch cost"), ("per_yield", "Cost per yield unit")):
            row = tk.Frame(self.prep_box, bg="#FFF4D0")
            row.pack(fill="x", pady=1)
            lab = tk.Label(row, text=title_case(label), bg="#FFF4D0", fg=CHARCOAL,
                           font=(f, 11, "bold"), )
            lab.pack(side="left")
            val = tk.Label(row, text="", bg="#FFF4D0", fg=CHARCOAL,
                           font=(f, 11, "bold"), wraplength=130, justify="right", anchor="e")
            val.pack(side="right", padx=(8, 0))
            self.prep_totals[key] = (lab, val)
        self.yield_cost_row = tk.Frame(right, bg="#FFFFFF")
        self.yield_cost_lab = tk.Label(self.yield_cost_row, text=title_case("Cost per yield unit"),
                                       bg="#FFFFFF", fg=CHARCOAL, font=(f, 11, "bold"))
        self.yield_cost_lab.pack(side="left")
        self.yield_cost_val = tk.Label(self.yield_cost_row, text="", bg="#FFFFFF", fg=CHARCOAL,
                                       font=(f, 11, "bold"), wraplength=130, justify="right",
                                       anchor="e")
        self.yield_cost_val.pack(side="right", padx=(8, 0))
        self.totals = {}
        for key, label, bold in (("food", "Food total", True), ("q", "Q-factor", False),
                                 ("after", "Total after Q-factor", True),
                                 ("portion", "Portion cost", True), ("cogs", "COGS", False),
                                 ("sell", "Suggested selling price", True),
                                 ("gp", "Gross Profit (suggested)", True)):
            row = tk.Frame(right, bg="#FFFFFF")
            row.pack(fill="x", pady=1)
            lab = tk.Label(row, text=title_case(label), bg="#FFFFFF", fg=CHARCOAL,
                           font=(f, 11, "bold" if bold else "normal"))
            lab.pack(side="left")
            val = tk.Label(row, text="", bg="#FFFFFF", fg=CHARCOAL,
                           font=(f, 11, "bold" if bold else "normal"), width=10, anchor="e")
            val.pack(side="right", padx=(8, 0))
            self.totals[key] = (lab, val)
        self.actuals = tk.Frame(right, bg="#FFFFFF")
        self.actuals.pack(fill="x")
        self.actual_rows = {}
        for key, label in (("menu", "Menu price"),
                           ("actual_pct", "Food cost at menu price"),
                           ("actual_gp", "Gross Profit (at menu price)")):
            row = tk.Frame(self.actuals, bg="#FFFFFF")
            row.pack(fill="x", pady=1)
            lab = tk.Label(row, text=title_case(label), bg="#FFFFFF", fg=CHARCOAL,
                           font=(f, 11, "bold"))
            lab.pack(side="left")
            val = tk.Label(row, text="", bg="#FFFFFF", fg=CHARCOAL, font=(f, 11, "bold"),
                           width=10, anchor="e")
            val.pack(side="right", padx=(8, 0))
            self.actual_rows[key] = (lab, val)
        cur = self.app.db.currency() or ""
        ten, twelve = ((10000, 12500) if cur in rules.WHOLE_CURRENCIES else (10, 12.5))
        tk.Label(right, text="Unit Cost is the EP cost: the AP price\n÷ the Yield % from "
                 f"Inventory.\nExample: {rules.format_money(ten, cur)}/kg at 80% = "
                 f"{rules.format_money(twelve, cur)}/kg.",
                 bg="#FFFFFF", fg=STEEL, font=(f, 9), justify="left").pack(anchor="w", pady=(8, 0))
        tk.Label(right, text="Seasonings and uncosted recipe\nlines are covered by the Q-factor.",
                 bg="#FFFFFF", fg=STEEL, font=(f, 9), justify="left").pack(anchor="w", pady=(6, 0))

    def build_recipe(self):
        f = self.app.family
        fields = tk.Frame(self.body, bg=BG)
        fields.pack(fill="x")
        self.entry(fields, "Station", "station", width=16, numeric=False, row=0, col=0)
        self.portions_row(fields, row=0, col=2)
        self.yield_row(fields, row=0, col=4)
        self.entry(fields, "Hold at", "holding_temp", row=0, col=7)
        self.combo(fields, "holding_temp_unit", units.TEMP_UNITS, 0, 9, "°C")
        self.flags_row(fields, row=1)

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
        # 0.3.9: "Contains: Milk, Wheat" right under the header, highlighted like LOW
        self.contains_box = self.make_contains(left)
        # The button bar is packed BEFORE the list, so a long list can never push it off the
        # bottom of a small window (1024x768).
        bar = tk.Frame(left, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        self.lines = self.make_tree(left, [("amt", "Amount", 100, "e"),
                                           ("name", "Ingredient", 200, "w")], height=4)
        self.lines.tag_configure("text", foreground=STEEL)
        self.lines.bind("<Double-1>", self.dbl_line)
        self.lines.bind("<Return>", lambda e: self.lines.selection() and self.edit_line())
        row_menu(self.lines, self.line_menu_entries)
        bar1 = tk.Frame(bar, bg=BG)
        bar1.pack(fill="x")
        bar2 = tk.Frame(bar, bg=BG)
        bar2.pack(fill="x", pady=(4, 0))
        for row, text, cmd in ((bar1, "Add Ingredient", self.add_costed),
                               (bar1, "Add Uncosted Line", self.add_text),
                               (bar2, "Edit", self.edit_line), (bar2, "Remove", self.remove_line),
                               (bar2, "Up", lambda: self.move_line(-1)),
                               (bar2, "Down", lambda: self.move_line(1))):
            ttk.Button(row, text=text, command=cmd, style="Small.TButton", width=button_width(text)).pack(side="left", padx=(0, 4))

        right = tk.Frame(mid, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(16, 0))
        head = tk.Frame(right, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text="Method", bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(side="left")
        # 0.3.8: the top "+ Add Step" is gone; Add Step is at the bottom (packed before the
        # list, so it is always on screen) and on the right-click menu.
        tk.Label(head, text="  (double-click or right-click a step)", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(side="left")
        self.step_bar = bar = tk.Frame(right, bg=BG)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        # 0.3.9: an optional cross-contact note (shared fryer, shared grill), above Step 1.
        # Two lines that wrap, so a longer note is read in full.
        cc = tk.Frame(right, bg=BG)
        cc.pack(fill="x", pady=(2, 4))
        cc_head = tk.Frame(cc, bg=BG)
        cc_head.pack(fill="x")
        tk.Label(cc_head, text="Cross-contact", bg=BG, fg=ALLERGEN_FG,
                 font=(f, 10, "bold")).pack(side="left")
        tk.Label(cc_head, text="  optional, e.g. shared fryer or grill", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(side="left")
        self.cross_entry = tk.Text(cc, height=2, font=(f, 10), wrap="word", relief="solid",
                                   bd=1, highlightthickness=0, fg=CHARCOAL)
        self.cross_entry.pack(fill="x")
        self.cross_entry.insert("1.0", self.recipe.get("cross_contact") or "")
        for ev in ("<FocusOut>", "<KeyRelease>"):
            self.cross_entry.bind(ev, self.save_cross_contact, add="+")
        self.steps = self.make_tree(right, [("n", "#", 30, "e"), ("text", "Step", 200, "w"),
                                            ("temp", "Temp", 125, "w"), ("time", "Time", 60, "w")],
                                    height=4)
        self.steps.configure(style="Steps.Treeview")
        self.steps.bind("<Double-1>", self.dbl_step)
        self.steps.bind("<Return>", lambda e: self.steps.selection() and self.edit_step())
        row_menu(self.steps, self.step_menu_entries)
        self.steps.bind("<Configure>", self._on_steps_resize)
        self._steps_last_width = 0
        self.step_buttons = {}
        for text, cmd in (("Add Step", self.add_step), ("Edit", self.edit_step),
                          ("Remove", self.remove_step), ("Up", lambda: self.move_step(-1)),
                          ("Down", lambda: self.move_step(1))):
            b = ttk.Button(bar, text=text, command=cmd, style="Small.TButton", width=button_width(text))
            b.pack(side="left", padx=(0, 4))
            self.step_buttons[text] = b

    RIGHT_CLICK = RIGHT_CLICK       # Button-3; on a Mac also Button-2 and Control-click

    def save_cross_contact(self, _e=None):
        text = " ".join(self.cross_entry.get("1.0", "end-1c").split())
        if text != (self.recipe.get("cross_contact") or ""):
            self.app.db.update_recipe(self.rid, cross_contact=text or None)

    def make_contains(self, parent):
        """The highlighted 'Contains:' line (shown only when the dish has an allergen)."""
        box = tk.Frame(parent, bg=BG)
        box.pack(fill="x")
        self.contains = tk.Label(box, text="", bg=LOW_BG, fg=LOW_FG,
                                 font=(self.app.family, 11, "bold"), anchor="w", justify="left",
                                 padx=8, pady=3, wraplength=440)
        return box

    def show_contains(self, names):
        text = costing.contains_text(names)
        self.contains.config(text=text)
        if text:
            self.contains.pack(fill="x", pady=(2, 4))
        else:
            self.contains.pack_forget()

    def save_notes(self, _e=None):
        text = self.notes.get("1.0", "end-1c")
        if text != (self.recipe["notes"] or ""):
            self.app.db.update_recipe(self.rid, notes=text)

    def make_tree(self, parent, cols, height):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="both", expand=True)
        tree = StripedTreeview(frame, columns=[c[0] for c in cols], show="headings",
                            selectmode="browse", height=height)
        for k, t, w, a in cols:
            set_heading(tree, k, t, w, a, stretch=(k in ("name", "text")))
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return tree

    # -- refresh ----------------------------------------------------------
    def shown(self, amount, unit, pack_count=None):
        v, u = units.display_safe(amount, unit, self.system.get(), pack_count)
        return v, u

    def refresh(self):
        db = self.app.db
        purchase.sync_auto_portions(db, self.rid)
        card = costing.cost_card(db, self.rid)
        self.card = card
        # 0.3.9: every allergen, rolled up from the ingredients (House-Made ones included)
        self.show_contains(card["contains"])
        self.status.config(text="  ·  ".join("Not costed: " + e for e in card["errors"]))
        sel = self.lines.selection()
        self.lines.delete(*self.lines.get_children())
        if self.view == "cost":
            for c in card["lines"]:
                if not c.get("costed", True):
                    if c["amount"] is not None and c["unit"]:
                        v, u = self.shown(c["amount"], c["unit"])
                        qty, size = units.fmt(v), u
                    else:
                        qty, size = "", ""
                    amt = f"{qty} {size}".strip()
                    self.lines.insert("", "end", iid=str(c["line"]["id"]), tags=("text",),
                                      values=(c["name"] + "  (covered by Q-factor)",
                                              amt, "", money(self.app, 0),
                                              money(self.app, 0), ""))
                    continue
                v, u = self.shown(c["amount"], c["unit"], c["pack_count"])
                uc = (None if c["unit_cost"] is None else
                      c["unit_cost"] * units.convert(1.0, u, c["unit"], c["pack_count"]))
                self.lines.insert("", "end", iid=str(c["line"]["id"]), values=(
                    c["name"], f"{units.fmt(v)} {u}".strip(),
                    "—" if c.get("yield_pct") is None else units.fmt(c["yield_pct"]),
                    rules.unit_cost_text(uc, u, self.app.db.currency()),
                    money(self.app, c["total"]), "★" if c["main"] else ""))
            t = self.totals
            t["food"][1].config(text=money(self.app, card["food_total"]))
            t["q"][0].config(text=title_case(f"Q-factor {units.fmt(card['q_pct'])}%"))
            t["q"][1].config(text=money(self.app, card["q_money"]))
            t["after"][1].config(text=money(self.app, card["total_after_q"]))
            t["portion"][0].config(text=title_case(f"Portion cost (÷ {units.fmt(card['portions'])})"))
            t["portion"][1].config(text=money(self.app, card["portion_cost"]))
            t["cogs"][0].config(text=f"COGS {units.fmt(card['cogs_pct'])}%")
            t["sell"][0].config(text=title_case("Suggested selling price"))
            t["sell"][1].config(text=money(self.app, card["selling_price"]))
            t["gp"][0].config(text=title_case("Gross Profit (suggested)"))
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
            self.apply_prep_summary(card)
            self.refresh_link()
        else:
            costed = {c["line"]["id"]: c for c in card["lines"] if c.get("costed", True)}
            for ln in db.list_lines(self.rid):
                if ln["kind"] == "costed":
                    c = costed[ln["id"]]
                    v, u = self.shown(c["amount"], c["unit"], c["pack_count"])
                    self.lines.insert("", "end", iid=str(ln["id"]),
                                      values=(f"{units.fmt(v)} {u}", c["name"]))
                else:
                    amt = ""
                    if ln.get("amount") and ln.get("unit"):
                        v, u = self.shown(ln["amount"], ln["unit"])
                        amt = f"{units.fmt(v)} {u}"
                    self.lines.insert("", "end", iid=str(ln["id"]), tags=("text",),
                                      values=(amt, ln["text"] + "   (not costed)"))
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
            # 0.3.9: tighter rows: the font's own line height per line, plus a small gap
            line_h = self._wrap_font.metrics("linespace") if getattr(
                self, "_wrap_font", None) else 18
            style = ttk.Style(self)
            style.configure("Steps.Treeview", rowheight=line_h * lines_max + 6)
            self.reselect(self.steps, ssel)
        self.reselect(self.lines, sel)
        self.refresh_yield()
        self.refresh_portions()
        self.apply_serving_lock()

    def serving_locked(self):
        """0.3.14: a single-portion plated dish has no Serving Size to type (it IS the
        portion). Prep / Sub-Recipe, Batch / Catering, or more than one portion unlocks it."""
        r = self.recipe or {}
        if r.get("is_prep") or r.get("is_batch"):
            return False
        return (r.get("portions") or 1) <= 1

    def apply_serving_lock(self):
        if self.view != "cost" or not hasattr(self, "serving_entry"):
            return
        try:
            locked = self.serving_locked()
            self.serving_entry.configure(state="disabled" if locked else "normal")
            self.serving_combo.configure(state="disabled" if locked else "readonly")
            self.serving_label.configure(fg=STEEL if locked else CHARCOAL)
        except tk.TclError:
            pass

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

    def apply_prep_summary(self, card):
        """Prep dishes highlight batch cost and hide selling-price fields. Any dish
        with a batch yield still shows Cost per yield unit."""
        prep = bool(self.recipe.get("is_prep"))
        cur = self.app.db.currency()
        per = purchase.cost_per_yield_text(card, cur)
        for w in getattr(self, "sell_field_widgets", []):
            try:
                (w.grid_remove if prep else w.grid)()
            except tk.TclError:
                pass
        for key in ("cogs", "sell", "gp"):
            if key in self.totals:
                (self.totals[key][0].master.pack_forget() if prep
                 else self.totals[key][0].master.pack(fill="x", pady=3))
        if prep:
            self.actuals.pack_forget()
            self.prep_box.pack(fill="x", pady=(0, 8), after=self.link_box)
            self.prep_totals["batch"][1].config(text=money(self.app, card["total_after_q"]))
            self.prep_totals["per_yield"][1].config(text=per or "set the batch yield")
            self.yield_cost_row.pack_forget()
        else:
            self.prep_box.pack_forget()
            if per:
                self.yield_cost_row.pack(fill="x", pady=(0, 6), after=self.link_box)
                self.yield_cost_val.config(text=per)
            else:
                self.yield_cost_row.pack_forget()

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
            ttk.Button(self.link_box, text="Make House-Made Item",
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
        UncostedDialog(self, None)

    def edit_line(self):
        lid = self.selected(self.lines)
        if lid is None:
            return
        line = self.app.db.get_line(lid)
        if line["kind"] == "costed":
            IngredientDialog(self, line)
            return
        UncostedDialog(self, line)

    def remove_line(self):
        lid = self.selected(self.lines)
        if lid is not None and confirm(self, "Remove", "Remove this line from the dish?",
                                       icon="question"):
            self.app.db.delete_line(lid)
            self.refresh()

    def insert_line(self, where):
        """0.3.8 right-click Insert Above / Insert Below: add an ingredient right there."""
        ref = self.selected(self.lines)
        if ref is None:
            return None
        before = {ln["id"] for ln in self.app.db.list_lines(self.rid)}
        dlg = IngredientDialog(self, None)

        def placed(e):
            if e.widget is not dlg:
                return
            new = [ln["id"] for ln in self.app.db.list_lines(self.rid) if ln["id"] not in before]
            if new and self.winfo_exists():
                self.app.db.place_line(new[0], ref, where)
                self.refresh()
                if self.lines.exists(str(new[0])):
                    self.lines.selection_set(str(new[0]))
        dlg.bind("<Destroy>", placed, add="+")
        return dlg

    def line_menu_entries(self, iid):
        """Right-click menu on the ingredient list."""
        if not iid:
            return [("Add Ingredient", self.add_costed), ("Add Uncosted Line", self.add_text)]
        extra = [("Set Main Item", self.set_main)] if self.view == "cost" else []
        return order_entries(list(self.lines.get_children()), iid, self.edit_line,
                             self.remove_line, self.insert_line, self.move_line, extra)

    def step_menu_entries(self, iid):
        """Right-click menu on the Method list (or just Add Step on empty space)."""
        if not iid:
            return [("Add Step", self.add_step)]
        ids = list(self.steps.get_children())
        first, last = bool(ids) and iid == ids[0], bool(ids) and iid == ids[-1]
        return [("Edit", self.edit_step), ("Delete", self.remove_step), None,
                ("Insert Step Above", lambda: self.insert_step("above")),
                ("Insert Step Below", lambda: self.insert_step("below")), None,
                ("Move Up", lambda: self.move_step(-1), not first),
                ("Move Down", lambda: self.move_step(1), not last)]

    def move_line(self, d):
        lid = self.selected(self.lines)
        if lid is not None:
            self.app.db.move("recipe_lines", lid, d)
            self.refresh()

    def set_main(self):
        """Set Main Item is a toggle (0.3.15): on a line that is not the main item it stars
        it; on the line that already has the star it clears the star."""
        lid = self.selected(self.lines)
        if lid is not None:
            try:
                if self.app.db.get_recipe(self.rid).get("main_line_id") == lid:
                    self.app.db.set_main_line(self.rid, None)
                else:
                    self.app.db.set_main_line(self.rid, lid)
            except ValueError as e:
                messagebox.showinfo("Main item", str(e), parent=self)
                return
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
        """The right-click menu for a step (iid), or just 'Add Step' on empty space."""
        return build_menu(self, self.step_menu_entries(iid))

    def step_menu(self, event):
        return self.steps._menu_show(event) if hasattr(self.steps, "_menu_show") else None

    def make_house_item(self):
        r = self.recipe
        amt, unit, src = costing.effective_yield(self.app.db, self.rid)
        if not amt or not unit:
            messagebox.showinfo("House-Made item", "Set the batch yield first (for example "
                                "1 kg), so the cost per L or kg can be worked out. If the "
                                "yield box says Automatic, add ingredients with a weight or "
                                "a volume first.", parent=self)
            return
        try:
            dim = units.dimension(unit)
        except units.UnitError:
            dim = None
        if dim not in ("weight", "volume"):
            messagebox.showinfo("House-Made item", "The batch yield needs to be a weight or "
                                "a volume (for example 1,085 g or 5 L), not a count, so the "
                                "cost per kg or per L can be worked out.", parent=self)
            return
        basis = "L" if dim == "volume" else "kg"
        # Persist the automatic yield so the House-Made cost has a number to use.
        if not r.get("yield_amount") or not r.get("yield_unit"):
            self.app.db.update_recipe(self.rid, yield_amount=amt, yield_unit=unit,
                                      yield_is_manual=0)
        existing = self.app.db.house_item_for_recipe(self.rid)
        if existing:
            messagebox.showinfo("House-Made item",
                                f"'{existing['description']}' is already the House-Made item "
                                "for this dish. Open it in Inventory to change it.",
                                parent=self)
            return
        try:
            self.app.db.add_item(dict(area=rules.HOUSE_MADE, description=r["name"], on_hand=0,
                                      unit=basis, recipe_id=self.rid))
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.refresh()

    # -- printing ---------------------------------------------------------
    def write_pdf(self, path, factor=1.0, view=None):
        fn = pdf.cost_card_pdf if (view or self.view) == "cost" else pdf.recipe_pdf
        fn(self.app.db, self.rid, path, self.system.get(), factor)

    def default_name(self, view=None, factor=1.0):
        label = "Cost Card" if (view or self.view) == "cost" else "Recipe"
        safe = "".join(ch for ch in self.recipe["name"] if ch not in '\\/:*?"<>|').strip()
        return f"{safe} - {label}" + (f" x{units.fmt(factor)}" if factor != 1 else "") + ".pdf"

    def save_pdf(self, factor=1.0, view=None, parent=None):
        parent = parent or self
        downloads = Path.home() / "Downloads"
        held = release_grab(parent)
        try:
            path = filedialog.asksaveasfilename(
                parent=parent, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=self.default_name(view, factor))
        finally:
            restore_grab(held)
        if path:
            try:
                self.write_pdf(path, factor, view)
            except OSError as e:
                messagebox.showerror("Save PDF", "Could not save the PDF there "
                                     f"({e.strerror or 'the file cannot be written'}). "
                                     "Pick another folder.", parent=parent)
                return
            except Exception:
                messagebox.showerror("Save PDF", "Sorry, BrigadeOS could not write that PDF. "
                                     "The saved dish is unchanged. Try again, or pick another "
                                     "folder.", parent=parent)
                return
            self.status.config(text=f"Saved {path}", fg=STEEL)

    def print_view(self, factor=1.0, view=None):
        path = os.path.join(tempfile.gettempdir(), self.default_name(view, factor))
        try:
            self.write_pdf(path, factor, view)
            open_file(path)  # opens in the PDF viewer, where you press Print
        except OSError as e:
            messagebox.showerror("Print", "Could not open the page to print "
                                 f"({e.strerror or 'no PDF viewer found'}). Use Save PDF… "
                                 "and open the file yourself.", parent=self)


def _same(a, b):
    try:
        return abs(float(str(a).replace(",", "").replace(" ", "")) -
                   float(str(b).replace(",", "").replace(" ", ""))) < 1e-9
    except ValueError:
        return False


# ----------------------------------------------------------------------
class IngredientDialog(tk.Toplevel):
    def __init__(self, screen, line):
        super().__init__(screen.app)
        self.screen, self.line, self.db = screen, line, screen.app.db
        self.title("Edit Ingredient" if line else "Add Ingredient")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = screen.app.family
        self.items = [i for i in self.db.list_items() if i.get("recipe_id") != screen.rid]
        self.labels = [f"{i['description']}  ({i['area']})" for i in self.items]
        self.item_var = tk.StringVar()
        self.amount = tk.StringVar(value=units.fmt(line["amount"]) if line else "")
        self.unit = tk.StringVar(value=line["unit"] if line else "")
        tk.Label(self, text=title_case("Inventory item"), bg=BG, font=(f, 11)).grid(row=0, column=0, sticky="nw",
                                                                       pady=(6, 0))
        item_fr = tk.Frame(self, bg=BG)
        item_fr.grid(row=0, column=1, columnspan=2, sticky="w", pady=4)
        self.item_cb = searchable_combo(item_fr, self.item_var, self.labels, width=40)
        self.item_cb.pack(side="top", anchor="w")
        tk.Label(item_fr, text="Type to search. Esc clears.", bg=BG, fg=STEEL,
                 font=(f, 9)).pack(anchor="w")
        tk.Label(self, text=title_case("Amount"), bg=BG, font=(f, 11)).grid(row=1, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.amount, width=12).grid(row=1, column=1, sticky="w")
        self.unit_cb = unit_combo(self, self.unit, [], width=8)
        self.unit_cb.grid(row=1, column=2, sticky="w", padx=8)
        self.weight_note = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10),
                                    justify="left", wraplength=270)
        self.weight_note.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.preview = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), justify="left",
                                wraplength=400)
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
        """Every unit box shows the one master list. A unit that cannot be costed is still
        offered; Save explains what is needed."""
        return list(units.MASTER_UNITS)

    def on_item(self, keep_unit=False):
        item = self.current_item()
        if not item:
            return
        allowed = self.allowed_units(item)
        self.unit_cb.configure(values=allowed, height=len(allowed))
        if not keep_unit or self.unit.get() not in allowed:
            # Start on a unit that can actually be costed, if there is one; otherwise the item's unit.
            fits = costing.line_unit_choices(self.db, item)
            default = item.get("unit") if item.get("unit") in allowed else None
            self.unit.set((fits[0] if fits else default) or allowed[0])
        counted = False
        try:
            counted = units.dimension(item["unit"], item.get("pack_count")) == "count"
        except units.UnitError:
            pass
        self.weight_note.config(text=costing.label_note(item) or
                                (costing.weight_note(item) if counted else ""))
        self.update_preview()

    def update_preview(self):
        item = self.current_item()
        if not item:
            return
        try:
            amt = parse_number(self.amount.get())
            c = costing.line_cost(self.db, dict(item_id=item["id"], amount=amt,
                                                unit=self.unit.get()), 1.0, {self.screen.rid})
            self.preview.config(text=f"{units.fmt(amt)} {self.unit.get()} × "
                                f"{rules.unit_cost_text(c['unit_cost'], self.unit.get(), self.screen.app.db.currency())}"
                                f" = {money(self.screen.app, c['total'])}")
        except (ValueError, costing.CostError, units.UnitError) as e:
            self.preview.config(text=str(e) if isinstance(e, costing.CostError) else "")

    def save(self):
        item = self.current_item()
        if not item:
            typed = (self.item_var.get() or "").strip()
            messagebox.showerror(
                "Cannot save",
                (f"There is no inventory item called '{typed}'. Type a name to search, "
                 "then pick one from the list." if typed else
                 "Pick an inventory item. Type a name to search, then pick one from the list."),
                parent=self)
            return
        why = costing.why_unit_does_not_fit(self.db, item, self.unit.get(), "ingredient")
        if why:
            messagebox.showerror("Cannot save", why, parent=self)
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
            self.title("Edit Step")
        elif insert:
            self.title(f"Insert Step {insert[1].title()}")
        else:
            self.title("Add Step")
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
            self.both.config(text=units.both_temps(parse_number(self.temp.get()), self.temp_u.get()))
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


class UncostedDialog(tk.Toplevel):
    """An uncosted line: the ingredient as text, with an optional amount and unit
    (for example 750 mL  Water). It is not costed, but it scales with the dish."""
    def __init__(self, screen, line):
        super().__init__(screen.app)
        self.screen, self.line, self.db = screen, line, screen.app.db
        self.title("Edit Uncosted Line" if line else "Add Uncosted Line")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        f = screen.app.family
        self.text = tk.StringVar(value=line["text"] if line else "")
        self.amount = tk.StringVar(value=units.fmt(line["amount"]).replace(",", "")
                                   if line and line.get("amount") else "")
        self.unit = tk.StringVar(value=(line.get("unit") or "") if line else "")
        tk.Label(self, text="Line (for example: Water, or salt and pepper to taste)",
                 bg=BG, font=(f, 11)).grid(row=0, column=0, columnspan=3, sticky="w")
        e = ttk.Entry(self, textvariable=self.text, width=46)
        e.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        tk.Label(self, text="Amount (optional)", bg=BG, font=(f, 11)).grid(row=2, column=0,
                                                                       sticky="w")
        ttk.Entry(self, textvariable=self.amount, width=10).grid(row=2, column=1, sticky="w")
        self.unit_cb = unit_combo(self, self.unit, [""] + list(units.MASTER_UNITS), width=7)
        self.unit_cb.grid(row=2, column=2, sticky="w", padx=8)
        tk.Label(self, text="An amount lets this line scale with the dish. It is never costed.",
                 bg=BG, fg=STEEL, font=(f, 10)).grid(row=3, column=0, columnspan=3, sticky="w",
                                                     pady=(6, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=4, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="left")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="left", padx=8)
        self.bind("<Escape>", lambda e: self.destroy())
        e.bind("<Return>", lambda ev: self.save())
        modal(self, screen.app)
        e.focus_set()

    def save(self):
        try:
            if self.line:
                self.db.update_line(self.line["id"], text=self.text.get(),
                                    amount=self.amount.get(), unit=self.unit.get())
            else:
                self.db.add_text_line(self.screen.rid, self.text.get(), self.amount.get(),
                                      self.unit.get())
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.destroy()
        self.screen.refresh()


class ScaleDialog(tk.Toplevel):
    """Scale a dish by its MAIN ITEM: type how much of the main item you want now, in any unit
    of the same kind (2 lb can become 5 kg). Every line scales by the same factor and stays in
    its own unit. Prints a new page; the saved dish stays as it was (spec section 7)."""
    def __init__(self, screen):
        super().__init__(screen.app)
        self.screen, self.db = screen, screen.app.db
        self.title("Scale Dish")
        self.configure(bg=BG, padx=22, pady=16)
        self.resizable(False, False)
        f = screen.app.family
        r = screen.recipe
        self.cands = costing.scalable_lines(self.db, screen.rid)
        self.labels = [f"{c['name']}  ({units.fmt(c['amount'])} {c['unit']})" for c in self.cands]
        self.main_var = tk.StringVar()
        self.amount = tk.StringVar()
        self.unit = tk.StringVar()
        tk.Label(self, text=title_case("Main item (the ingredient you size the batch on)"), bg=BG,
                 font=(f, 11)).grid(row=0, column=0, columnspan=3, sticky="w")
        self.main_cb = searchable_combo(self, self.main_var, self.labels, width=46)
        self.main_cb.grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 10))
        self.main_note = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), justify="left")
        self.main_note.grid(row=2, column=0, columnspan=3, sticky="w")
        tk.Label(self, text=title_case("New amount"), bg=BG, font=(f, 11)).grid(row=3, column=0, sticky="w",
                                                                  pady=(6, 0))
        self.amount_entry = ttk.Entry(self, textvariable=self.amount, width=10)
        self.amount_entry.grid(row=3, column=1, sticky="w", pady=(6, 0))
        self.unit_cb = unit_combo(self, self.unit, [], width=7)
        self.unit_cb.grid(row=3, column=2, sticky="w", padx=6, pady=(6, 0))
        self.math = tk.Label(self, text="", bg=BG, fg=CHARCOAL, font=(f, 11), justify="left",
                             wraplength=520)
        self.math.grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 4))
        # the preview: every line, before and after
        box = tk.Frame(self, bg=BG)
        box.grid(row=5, column=0, columnspan=3, sticky="ew")
        self.prev = ttk.Treeview(box, columns=("name", "was", "now"), show="headings",
                                 selectmode="none", height=7)
        for k, t, w, a in (("name", "Ingredient", 230, "w"), ("was", "Saved dish", 120, "e"),
                           ("now", "Scaled", 140, "e")):
            set_heading(self.prev, k, t, w, a, stretch=(k == "name"))
        sb = ttk.Scrollbar(box, orient="vertical", command=self.prev.yview)
        self.prev.configure(yscrollcommand=sb.set)
        self.prev.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.totals = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), justify="left")
        self.totals.grid(row=6, column=0, columnspan=3, sticky="w", pady=(4, 0))
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=7, column=0, columnspan=3, sticky="w", pady=(12, 0))
        ttk.Button(bar, text="Save Scaled Recipe PDF…",
                   command=lambda: self.out("recipe")).pack(side="left")
        ttk.Button(bar, text="Save Scaled Cost Card PDF…",
                   command=lambda: self.out("cost")).pack(side="left", padx=8)
        ttk.Button(bar, text="Close", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        self.amount.trace_add("write", lambda *a: self.update_math())
        self.unit.trace_add("write", lambda *a: self.update_math())
        self.main_cb.bind("<<ComboboxSelected>>", lambda e: self.on_main())
        start = 0
        for i, c in enumerate(self.cands):
            if c["line"]["id"] == r["main_line_id"]:
                start = i
        if self.cands:
            self.main_var.set(self.labels[start])
        self.on_main()
        modal(self, screen.app)
        self.amount_entry.focus_set()
        self.amount_entry.select_range(0, "end")

    def main(self):
        lab = self.main_var.get()
        return self.cands[self.labels.index(lab)] if lab in self.labels else None

    def on_main(self):
        m = self.main()
        if not m:
            self.main_note.config(text="This dish has no ingredient with an amount yet. Add an "
                                  "ingredient first, then scale it.")
            self.unit_cb.configure(values=[])
            self.update_math()
            return
        chosen_is_saved = m["line"]["id"] == self.screen.recipe["main_line_id"]
        self.main_note.config(text="" if chosen_is_saved or not m["costed"] else
                              "This becomes the dish's main item when you save a PDF.")
        choices = list(units.MASTER_UNITS)
        self.unit_cb.configure(values=choices, height=len(choices))
        self.unit.set(m["unit"] if m["unit"] in choices else choices[0])
        self.amount.set(units.fmt_input(m["amount"]))
        self.update_math()

    def factor(self):
        m = self.main()
        if not m:
            raise costing.CostError("Pick the main item first: the ingredient you size the "
                                    "batch on.")
        return costing.scale_factor_by_main(self.db, self.screen.rid, self.amount.get(),
                                            self.unit.get(), m["line"]["id"])

    def update_math(self):
        self.prev.delete(*self.prev.get_children())
        try:
            k = self.factor()
        except costing.CostError as e:
            self.math.config(text=str(e))
            self.totals.config(text="")
            return
        except ValueError as e:               # never show Python's own wording
            self.math.config(text="Check the New amount box: type a number, like 5.")
            return
        m = self.main()
        new_in_orig = k * m["amount"]
        same = self.unit.get() == m["unit"]
        self.math.config(text=(
            f"Scale factor = new ÷ original = {units.fmt(costing.parse_new_amount(self.amount.get()))} "
            f"{self.unit.get()}"
            + ("" if same else f" ({units.fmt(new_in_orig)} {m['unit']})")
            + f" ÷ {units.fmt(m['amount'])} {m['unit']} = {units.fmt(k)}"))
        for ln in costing.scaled_lines(self.db, self.screen.rid, k):
            self.prev.insert("", "end", values=(
                ln["name"] + ("" if ln["costed"] else "  (not costed)"),
                f"{units.fmt(ln['amount'])} {ln['unit']}",
                f"{units.fmt_amount(ln['scaled'])} {ln['unit']}"))
        card = costing.cost_card(self.db, self.screen.rid, k)
        extra = ""
        if card["yield_amount"]:
            extra = f"   ·   Batch yield: {units.fmt_amount(card['yield_amount'])} {card['yield_unit']}"
        self.totals.config(text=f"Portions: {units.fmt_amount(card['portions'])}{extra}"
                           f"   ·   Food total: {money(self.screen.app, card['food_total'])}")

    def out(self, view):
        try:
            k = self.factor()
        except costing.CostError as e:
            messagebox.showerror("Scale", str(e), parent=self)
            return
        except ValueError:
            messagebox.showerror("Scale", "Check the New amount box: type a number, like 5.",
                                 parent=self)
            return
        m = self.main()
        if m["costed"] and not self.screen.recipe["main_line_id"]:
            self.db.set_main_line(self.screen.rid, m["line"]["id"])   # remember the pick
            self.screen.refresh()
        self.screen.save_pdf(factor=k, view=view, parent=self)
