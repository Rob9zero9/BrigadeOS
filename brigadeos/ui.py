# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Tkinter screens: home and inventory (step 1)."""
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

from . import __version__, backup, costing, rules, units
from .db import Database
from .labels import title_case  # noqa: F401
from .ui_common import set_heading  # noqa: F401
from .ui_common import (ALLERGEN_FG, BG, CHARCOAL, DISABLED_FG, LOW_BG, LOW_FG, STEEL,
                        focus_list, install_keys, modal, money_text, release_grab,
                        restore_grab, searchable_combo, unit_combo)
from .ui_common import confirm, row_menu


def pick_font(root):
    """Inter or IBM Plex Sans if installed, else a plain sans-serif every OS has."""
    have = set(tkfont.families(root))
    for name in ("Inter", "IBM Plex Sans", "Segoe UI", "Helvetica Neue", "Arial",
                 "DejaVu Sans", "Liberation Sans"):
        if name in have:
            return name
    return "TkDefaultFont"


def ui_common_headless():
    from . import ui_common
    return ui_common.HEADLESS_DIALOGS


def fmt_num(v):
    if v is None:
        return ""
    return f"{v:.4f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


# Every icon size handed to the window manager (largest first).
ICON_SIZES = (256, 128, 64, 48, 32, 24, 16)

# 0.3.7: storage areas bought by volume, so Purchase Weight or Volume starts in L.
LIQUID_AREAS = ("Chemical", "Bar")


class App(tk.Tk):
    def __init__(self, db=None):
        super().__init__()
        self.db = db or Database()
        self.title(f"BrigadeOS {__version__}")
        # Fit the screen: 1200x760 where there is room, smaller on a 1024x768 screen
        # (leaves room for a taskbar). Buttons must never be pushed off the bottom.
        w, h = self.fit_size(self.winfo_screenwidth(), self.winfo_screenheight())
        self.geometry(f"{w}x{h}")
        self.minsize(min(900, w), min(560, h))
        self.configure(bg=BG)
        self.set_icon()
        self.family = pick_font(self)
        self.setup_styles()
        install_keys(self)            # Up/Down in every drop-down (lists use their own)
        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.current = None
        self.after(50, self.start)

    def set_icon(self):
        """The toque app icon on the window and taskbar. 0.3.7: every size is handed to the
        window manager through iconphoto (16, 24, 32 and 48 are drawn pixel by pixel), so
        the Linux Mint taskbar picks the one that fits and it stays sharp, not a blurred
        shrink of the big one."""
        import os
        import sys
        folder = os.path.join(os.path.dirname(__file__), "assets", "icon")
        try:
            self._icons = [tk.PhotoImage(master=self, file=os.path.join(
                folder, f"brigadeos-{s}.png")) for s in ICON_SIZES]
            self.iconphoto(True, *self._icons)
            if sys.platform.startswith("win"):
                self.iconbitmap(default=os.path.join(folder, "brigadeos.ico"))
        except (tk.TclError, OSError):
            self._icons = []          # no icon is not worth stopping the app for

    def report_callback_exception(self, exc, val, tb):
        """Anything unexpected: say so in plain words (no Python wording), keep the details in
        a log file next to the data, and carry on. The data is already saved."""
        import os
        import traceback
        where = ""
        try:
            log = os.path.join(os.path.dirname(os.path.abspath(self.db.path)), "error-log.txt")
            with open(log, "a", encoding="utf-8") as fh:
                fh.write("".join(traceback.format_exception(exc, val, tb)) + "\n")
            where = f"\n\nDetails for the developers were saved in:\n{log}"
        except Exception:
            pass
        self.last_error = val
        if ui_common_headless():
            return
        messagebox.showerror("BrigadeOS", "Sorry, BrigadeOS could not finish that. Your saved "
                             "data is safe, and you can carry on." + where, parent=self)

    @staticmethod
    def fit_size(screen_w, screen_h):
        """Start-up window size for a screen: 1200x760, or a bit smaller than the screen."""
        return min(1200, max(screen_w - 20, 640)), min(760, max(screen_h - 90, 480))

    # ------------------------------------------------------------------
    def setup_styles(self):
        f = self.family
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", font=(f, 11), background=BG, foreground=CHARCOAL)
        st.configure("TLabel", background=BG)
        # 0.3.9: a little less padding so all 8 buttons, the name and the backup reminder
        # fit a 760 px window without cutting off the top of the wordmark
        st.configure("Menu.TButton", font=(f, 14), padding=(18, 9), anchor="w",
                     background="#FFFFFF", foreground=CHARCOAL, borderwidth=1,
                     relief="solid", bordercolor="#C9CDD2")
        st.map("Menu.TButton",
               background=[("disabled", "#ECEEF0"), ("active", "#E6E9EC")],
               foreground=[("disabled", DISABLED_FG)])
        st.configure("TButton", padding=(12, 6), background="#E6E9EC")
        st.map("TButton", background=[("active", "#D8DCE0")])
        st.configure("Small.TButton", padding=(5, 3), font=(f, 10))
        # 0.3.7: the flour line's % box on the Baker's page (the 100%)
        st.configure("Flour.TEntry", fieldbackground="#FFF1C7")
        st.map("Small.TButton", background=[("pressed", "#FFFFFF"), ("active", "#D8DCE0")])
        st.configure("Treeview", font=(f, 11), rowheight=28, background="#FFFFFF",
                     fieldbackground="#FFFFFF")
        st.configure("Steps.Treeview", font=(f, 11), rowheight=28, background="#FFFFFF",
                     fieldbackground="#FFFFFF")
        st.configure("Treeview.Heading", font=(f, 10, "bold"), background="#E1E4E8",
                     foreground=CHARCOAL, padding=6)
        st.configure("TNotebook", background=BG)
        st.configure("TNotebook.Tab", font=(f, 11), padding=(16, 7))
        st.map("TNotebook.Tab", background=[("selected", "#FFFFFF")])

    def show(self, frame_cls, *args):
        if self.current is not None:
            self.current.destroy()
        self.current = frame_cls(self.container, self, *args)
        self.current.pack(fill="both", expand=True)

    def start(self):
        if self.db.currency() is None:
            SetupDialog(self)
        backup.auto_snapshot(self.db)   # today's restore point (one a day, newest 10 kept)
        self.show(HomeScreen)

    def money(self, v):
        return rules.format_money(v, self.db.currency())


# ----------------------------------------------------------------------
class Wordmark(tk.Frame):
    """'BrigadeOS' as one name: dark charcoal 'Brigade', muted steel gray 'OS'."""
    def __init__(self, parent, family, size=44):
        super().__init__(parent, bg=BG)
        font = (family, size, "bold")
        tk.Label(self, text="Brigade", font=font, fg=CHARCOAL, bg=BG, bd=0,
                 padx=0, pady=0).pack(side="left")
        tk.Label(self, text="OS", font=font, fg=STEEL, bg=BG, bd=0,
                 padx=0, pady=0).pack(side="left")


class SetupDialog(tk.Toplevel):
    """First run only. Pick your currency. It can be changed later in Settings."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Welcome to BrigadeOS")
        self.configure(bg=BG, padx=24, pady=20)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", lambda: None)
        f = app.family
        ttk.Label(self, text="First-time setup", font=(f, 15, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(self, text="Currency (you can change it later in Settings):").grid(
            row=1, column=0, columnspan=2, sticky="w")
        self.cur = tk.StringVar(value=rules.CURRENCY_LABELS[0])
        ttk.Combobox(self, textvariable=self.cur, values=rules.CURRENCY_LABELS, width=26,
                     height=len(rules.CURRENCY_LABELS),
                     state="readonly").grid(row=2, column=0, sticky="w", pady=(2, 12))
        ttk.Label(self, text="Restaurant or kitchen name (optional):").grid(
            row=3, column=0, columnspan=2, sticky="w")
        self.name = tk.StringVar()
        ttk.Entry(self, textvariable=self.name, width=40).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(2, 16))
        ttk.Button(self, text="Save and Start", command=self.save).grid(
            row=5, column=0, sticky="w")
        self.transient(app)
        self.wait_visibility()
        self.grab_set()
        app.wait_window(self)

    def save(self):
        self.app.db.set_currency(self.cur.get())
        self.app.db.set_restaurant_name(self.name.get())
        self.destroy()


class HomeScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        center = tk.Frame(self, bg=BG)
        center.place(relx=0.5, rely=0.46, anchor="center")
        Wordmark(center, app.family).pack(pady=(0, 4))
        name = app.db.restaurant_name()
        if name:
            tk.Label(center, text=name, font=(app.family, 15), fg=CHARCOAL,
                     bg=BG).pack(pady=(0, 2))
        tk.Label(center, text="Recipes, costing and inventory for working kitchens",
                 font=(app.family, 11), fg=STEEL, bg=BG).pack()
        tk.Label(center, text=f"{__version__}", font=(app.family, 10), fg=STEEL,
                 bg=BG).pack(pady=(2, 26))
        self.menu_buttons = []
        for label, built in rules.MENU:
            text = label if built else f"{label}   (not built yet)"
            btn = ttk.Button(center, text=text, style="Menu.TButton", width=34,
                             state="normal" if built else "disabled",
                             command=(lambda l=label: self.open(l)) if built else None)
            btn.pack(pady=3, fill="x")
            self.menu_buttons.append(btn)
            btn.bind("<Down>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
            btn.bind("<Up>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])
            btn.bind("<Return>", lambda e: e.widget.invoke())
        self.menu_buttons[0].focus_set()          # arrow keys and Enter work straight away
        msg = backup.reminder(app.db)
        if msg:
            note = tk.Label(center, text=msg, font=(app.family, 10), fg=LOW_FG, bg=BG,
                            cursor="hand2", wraplength=420, justify="center")
            note.pack(pady=(16, 0))
            note.bind("<Button-1>", lambda e: app.show(self.settings_cls()))

    @staticmethod
    def settings_cls():
        from .ui_settings import SettingsScreen
        return SettingsScreen

    def open(self, label):
        from .ui_recipes import RecipeListScreen
        if label == "Inventory":
            self.app.show(InventoryScreen)
        elif label == "Recipe Manager":
            self.app.show(RecipeListScreen, "recipe")
        elif label == "Cost Cards":
            self.app.show(RecipeListScreen, "cost")
        elif label == "Inventory Count":
            from .ui_count import CountScreen
            self.app.show(CountScreen)
        elif label == "Order Sheet":
            from .ui_count import OrderScreen
            self.app.show(OrderScreen)
        elif label == "Baker's Percentage":
            from .ui_bakers import BakersScreen
            self.app.show(BakersScreen)
        elif label == "Settings & Backup":
            self.app.show(self.settings_cls())
        elif label == "How to Use BrigadeOS":
            from .ui_help import HowToScreen
            self.app.show(HowToScreen)


# ----------------------------------------------------------------------
COLUMNS = [            # 0.3.6: sized so every tab, Bar included, fits a 1200 px window
    ("description", "Description", 170, "w"),
    ("allergens", "Allergens", 110, "w"),      # 0.3.9: short list, e.g. "Milk, Wheat"
    ("vendor", "Vendor", 90, "w"),
    ("on_hand", "On hand", 80, "e"),
    ("unit", "Unit", 70, "w"),
    ("par", "Par", 55, "e"),
    ("case", "Vendor sells by", 110, "e"),
    ("cost", "Price / cost", 100, "e"),
    ("per_unit", "Price per unit", 110, "e"),
    ("yield", "Yield %", 70, "e"),
    ("pour", "Cost per Pour", 142, "e"),       # Bar tab only (0.3.6)
    ("sds", "SDS", 60, "center"),               # Chemical tab only (0.3.6)
    ("status", "Status", 72, "w"),
]


def area_columns(area):
    """The columns one storage-area tab shows: Bar adds Cost per Pour, Chemical adds SDS."""
    return [c[0] for c in COLUMNS
            if (c[0] != "pour" or area == "Bar") and (c[0] != "sds" or area == "Chemical")]


class InventoryScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        db = app.db
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Inventory", font=(app.family, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)
        ttk.Button(top, text="Yields", command=self.open_yields).pack(side="left")
        ttk.Button(top, text="Export SDS List", command=self.export_sds).pack(side="left",
                                                                            padx=(8, 0))
        tk.Label(top, text="Check the vendor label for allergens.", font=(app.family, 11),
                 fg=ALLERGEN_FG, bg=BG).pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=(12, 8))
        self.trees = {}
        self.rows = {}
        for area in rules.AREAS:
            page = tk.Frame(self.nb, bg=BG)
            self.nb.add(page, text=area)
            tree = ttk.Treeview(page, columns=[c[0] for c in COLUMNS], show="headings",
                                selectmode="browse")
            for key, title, width, anchor in COLUMNS:
                set_heading(tree, key, title, width, anchor, stretch=(key == "description"))
            tree.configure(displaycolumns=area_columns(area))
            tree.tag_configure("low", background=LOW_BG, foreground=LOW_FG)
            tree.tag_configure("allergen", foreground=ALLERGEN_FG)
            sb = ttk.Scrollbar(page, orient="vertical", command=tree.yview)
            # 0.3.7: on a narrow screen (1024 px) the Bar tab's columns did not fit and were
            # cut off; a side-to-side scroll bar shows the rest.
            hsb = ttk.Scrollbar(page, orient="horizontal", command=tree.xview)
            def xset(first, last, hsb=hsb):
                # only shown when the columns are wider than the window
                if float(first) <= 0.0 and float(last) >= 1.0:
                    hsb.grid_remove()
                else:
                    hsb.grid()
                hsb.set(first, last)
            tree.configure(yscrollcommand=sb.set, xscrollcommand=xset)
            tree.grid(row=0, column=0, sticky="nsew")
            sb.grid(row=0, column=1, sticky="ns")
            hsb.grid(row=1, column=0, sticky="ew")
            page.grid_rowconfigure(0, weight=1)
            page.grid_columnconfigure(0, weight=1)
            tree.hsb = hsb
            tree.bind("<Double-1>", lambda e: self.edit())
            row_menu(tree, self.menu_entries)       # 0.3.8: right-click Edit / Delete
            self.trees[area] = tree
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.update_empty_hint())
        self.nb.bind("<Down>", lambda e: focus_list(self.trees[self.current_area()]))
        for t in self.trees.values():
            t.bind("<Return>", lambda e: e.widget.selection() and self.edit())

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x")
        ttk.Button(bar, text="Add Item", command=self.add).pack(side="left")
        ttk.Button(bar, text="Edit", command=self.edit).pack(side="left", padx=8)
        ttk.Button(bar, text="Delete", command=self.delete).pack(side="left")
        self.hint = tk.Label(bar, text="", font=(app.family, 10), fg=STEEL, bg=BG)
        self.hint.pack(side="right")
        self.refresh()

    def current_area(self):
        return rules.AREAS[self.nb.index(self.nb.select())]

    def export_sds(self, path=None):
        """0.3.7: one PDF that lists every Chemical item with its SDS web link, to print for
        the SDS binder. Saved where you pick (Downloads to start with)."""
        from pathlib import Path
        from tkinter import filedialog
        from . import pdf
        if path is None:
            downloads = Path.home() / "Downloads"
            path = filedialog.asksaveasfilename(
                parent=self, title="Save the SDS List", defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile="SDS List.pdf")
        if not path:
            return None
        try:
            pdf.sds_list_pdf(self.app.db, path)
        except OSError as e:
            messagebox.showerror("Export SDS List", "Could not save the PDF there "
                                 f"({e.strerror or 'the file cannot be written'}). "
                                 "Pick another folder.", parent=self)
            return None
        self.hint.config(text=f"SDS List saved: {path}")
        return path

    def open_yields(self):
        """0.3.6: Inventory > Yields, the trim and cooked yield reference list."""
        from .ui_yields import YieldsScreen
        self.app.show(YieldsScreen)

    def refresh(self):
        db, app = self.app.db, self.app
        for tree in self.trees.values():
            tree.delete(*tree.get_children())
        self.rows = {}
        for item in db.list_items():
            tree = self.trees[item["area"]]
            tags = []
            if rules.is_house_made(item["area"]):
                c, b, linked = costing.effective_house_cost(db, item)
                cost = "" if c is None else f"{app.money(c)}/{b}"
                if linked:
                    cost = (cost + " (recipe)") if cost else "set recipe yield"
                per_unit, status = "", ""
                par = "—"
                case = ""
                vendor = ""
                yld = ""
                pour = sds_txt = ""
            else:
                cost = app.money(item["price"])
                ppu = rules.price_per_unit(item)
                per_unit = "" if ppu is None else f"{app.money(ppu)}/{item['weight_unit']}"
                par = fmt_num(item["par"])
                case = ("" if not item["vendor_case_amount"] else
                        f"{fmt_num(item['vendor_case_amount'])} {item['vendor_case_unit']} case")
                vendor = item["vendor"] or ""
                yld = fmt_num(item["yield_pct"])
                pour = (costing.pour_text(db, item, app.money)
                        if item["area"] == "Bar" else "")
                from . import sds as _sds
                # 0.3.8: just "Link" when a web link is saved, else blank.
                sds_txt = "Link" if _sds.is_link(item.get("sds")) else ""
                status = ""
                if rules.is_low(item):
                    status = "LOW"
                    tags.append("low")
            iid = tree.insert("", "end", iid=str(item["id"]), tags=tags, values=(
                item["description"], item.get("allergens") or "", vendor, fmt_num(item["on_hand"]), item["unit"],
                par, case, cost, per_unit, yld, pour, sds_txt, status))
            self.rows[item["id"]] = item
        self.update_empty_hint()
        focus_list(self.trees[self.current_area()])

    def update_empty_hint(self):
        area = self.current_area()
        n = len(self.trees[area].get_children())
        self.hint.config(text="" if n else f"No items in {area} yet. Click Add Item.")

    def selected_id(self):
        tree = self.trees[self.current_area()]
        sel = tree.selection()
        return int(sel[0]) if sel else None

    def add(self):
        ItemDialog(self.app, self.current_area(), None, self.refresh)

    def edit(self):
        item_id = self.selected_id()
        if item_id is None:
            messagebox.showinfo("Edit", "Click an item first.", parent=self)
            return
        ItemDialog(self.app, self.current_area(), self.app.db.get_item(item_id), self.refresh)

    def menu_entries(self, iid):
        if not iid:
            return [("Add Item", self.add)]
        return [("Edit", self.edit), ("Delete", self.delete), None, ("Add Item", self.add)]

    def delete(self):
        item_id = self.selected_id()
        if item_id is None:
            messagebox.showinfo("Delete", "Click an item first.", parent=self)
            return
        delete_item(self, self.app, item_id, self.refresh)


def delete_item(parent, app, item_id, done):
    """Ask, then delete one inventory item (Inventory, Inventory Count and the Order Sheet)."""
    item = app.db.get_item(item_id)
    if item and confirm(parent, "Delete item", f"Delete '{item['description']}'?\n"
                        "This cannot be undone."):
        try:
            app.db.delete_item(item_id)
        except ValueError as e:
            messagebox.showerror("Cannot delete", str(e), parent=parent)
            return False
        done()
        return True
    return False


# ----------------------------------------------------------------------
class ItemDialog(tk.Toplevel):
    def __init__(self, app, area, item, on_saved):
        super().__init__(app)
        self.app, self.item, self.on_saved = app, item, on_saved
        self.title("Edit Item" if item else "Add Item")
        self.configure(bg=BG, padx=22, pady=18)
        self.resizable(False, False)
        def v(k, d=""):
            if item and k in ("price", "cost_per") and item.get(k) is not None:
                return tk.StringVar(value=money_text(item[k], app.db.currency()))  # 45 -> 45.00
            return tk.StringVar(value=fmt_num(item[k]) if item and isinstance(item.get(k), float)
                                else (item.get(k) if item and item.get(k) is not None else d))
        self.v = {
            "area": tk.StringVar(value=item["area"] if item else area),
            "description": v("description"), "vendor": v("vendor"),
            "allergens": v("allergens"),
            "on_hand": v("on_hand", "0"),
            "unit": v("unit", "each" if not item else ""),
            "pack_count": v("pack_count"), "pack_size": v("pack_size"),
            "purchase_weight": v("purchase_weight"),
            "weight_unit": v("weight_unit", "L" if (item["area"] if item else area)
                             in LIQUID_AREAS else "kg"),
            "price": v("price"), "net_weight": v("net_weight"),
            "net_weight_unit": self.weight_unit_var(item, "net"),
            "drained_weight": v("drained_weight"),
            "drained_weight_unit": self.weight_unit_var(item, "drained"), "par": v("par"),
            "yield_pct": v("yield_pct"),
            "vendor_case_amount": v("vendor_case_amount"),
            "vendor_case_unit": v("vendor_case_unit"),
            "cost_per": v("cost_per"), "cost_basis": v("cost_basis", "L"),
            # 0.3.6: bar pours and chemical SDS
            "pour_size": v("pour_size"), "pour_unit": v("pour_unit", "fl oz"),
            "sds": v("sds"),
        }

        self.body = tk.Frame(self, bg=BG)
        self.body.pack()
        self.purchased_rows, self.house_rows = [], []
        self.bar_rows, self.chem_rows = [], []
        self.row = 0
        self.field("Storage area", self.combo("area", rules.AREAS))
        self.field("Description", ttk.Entry(self.body, textvariable=self.v["description"], width=38))
        # 0.3.9: ONE Allergens box for every item, right under Description: type your own
        # (comma-separated) or tick the U.S. Big 9 from the Pick list.
        self.field("Allergens", self.allergen_box())
        # 0.3.8: On Hand, Purchase Weight or Volume and Vendor Sells By all use the ONE
        # standard unit list, in every storage area.
        self.field("On hand", self.pair("on_hand", "unit", units.STANDARD_UNITS, "Unit"))
        # purchased-only
        self.field("Vendor", ttk.Entry(self.body, textvariable=self.v["vendor"], width=38), "p")
        # 0.3.9: what the two pack fields mean, in one line above them
        self.pack_help = tk.Label(self.body, text=rules.PACK_SIZE_HELP, bg=BG, fg=STEEL,
                                  font=(app.family, 10), wraplength=470, justify="left")
        self.field("", self.pack_help, "p")
        self.field("Pack count", self.hinted(ttk.Entry, "pack_count", 10,
                                             "how many units come in what you buy, e.g. 24"),
                   "p")
        self.field("Pack size", self.pack_size_box(), "p")
        self.field("Purchase weight or volume", self.pair(
            "purchase_weight", "weight_unit", units.STANDARD_UNITS, None,
            "the size or amount the price buys, e.g. 18 kg, 9 L, 1 case"), "p")
        self.field("Price", self.money_box("price"), "p")
        # 0.3.8: the label net weight works for ANY item (a can, a bottle of beer, a jar of
        # oyster sauce). With a volume too, the item can be used in g or mL on a recipe.
        self.field("Label net weight", self.pair("net_weight", "net_weight_unit",
                                                 units.WEIGHT_PICK, None,
                                                 "what the label says one weighs, e.g. 1,150 g"),
                   "p")
        self.field("Drained weight", self.pair("drained_weight", "drained_weight_unit",
                                               units.WEIGHT_PICK, None,
                                               "cans only, optional"), "p")
        par_row = tk.Frame(self.body, bg=BG)
        ttk.Entry(par_row, textvariable=self.v["par"], width=12).pack(side="left")
        self.par_unit = tk.Label(par_row, text="", bg=BG, fg=CHARCOAL,
                                 font=(app.family, 11, "bold"))
        self.par_unit.pack(side="left", padx=(8, 0))
        self.par_label = self.field("Par", par_row, "p")
        self.v["unit"].trace_add("write", lambda *a: self.show_par_unit())
        self.show_par_unit()
        self.case_row = tk.Frame(self.body, bg=BG)
        ttk.Entry(self.case_row, textvariable=self.v["vendor_case_amount"],
                  width=12).pack(side="left")
        self.case_cb = unit_combo(self.case_row, self.v["vendor_case_unit"], [], width=8)
        self.case_cb.pack(side="left", padx=(8, 0))
        tk.Label(self.case_row, text="  (a case the vendor will not break; optional)", bg=BG,
                 fg=STEEL, font=(app.family, 10)).pack(side="left")
        self.field("Vendor sells by", self.case_row, "p")
        self.v["unit"].trace_add("write", lambda *a: self.update_case_units())
        self.update_case_units()
        self.field("Yield %", self.hinted(ttk.Entry, "yield_pct", 12, "type 80 for 80%"), "p")
        # Bar only: pour size, with the cost of one pour worked out as you type.
        pour = tk.Frame(self.body, bg=BG)
        ttk.Entry(pour, textvariable=self.v["pour_size"], width=12).pack(side="left")
        unit_combo(pour, self.v["pour_unit"], units.POUR_UNITS, width=8).pack(side="left",
                                                                            padx=(8, 0))
        self.pour_info = tk.Label(pour, text="", bg=BG, fg=STEEL, font=(app.family, 10))
        self.pour_info.pack(side="left", padx=(8, 0))
        self.field("Pour size", pour, "bar")
        for k in ("pour_size", "pour_unit", "price", "purchase_weight", "weight_unit",
                  "yield_pct", "unit", "pack_count"):
            self.v[k].trace_add("write", lambda *a: self.show_pour())
        # Chemical only: the SDS (safety data sheet), a web link or a copied file. Its row is
        # built only while the area is Chemical (see toggle), so other items stay short.
        self.sds_row_at = self.row
        self.sds_widgets = None
        self.row += 1
        # house-made-only
        self.recipes = app.db.list_recipes()
        self.recipe_labels = ["(none, type the cost)"] + [r["name"] for r in self.recipes]
        cur = 0
        if item and item.get("recipe_id"):
            cur = 1 + [r["id"] for r in self.recipes].index(item["recipe_id"])
        self.link_var = tk.StringVar(value=self.recipe_labels[cur])
        self.link_cb = searchable_combo(self.body, self.link_var, self.recipe_labels, width=30)
        self.field("Linked recipe", self.link_cb, "h")
        self.link_var.trace_add("write", lambda *a: self.toggle())
        self.cost_row = self.pair("cost_per", "cost_basis", rules.COST_BASES, None,
                                  money=True)
        self.field("Cost per", self.cost_row, "h")
        self.note = tk.Label(self.body, bg=BG, fg=STEEL, font=(app.family, 10), justify="left")
        self.note.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.row += 1

        btns = tk.Frame(self, bg=BG)
        btns.pack(fill="x", pady=(14, 0))
        ttk.Button(btns, text="Save", command=self.save).pack(side="left")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left", padx=8)
        self.v["area"].trace_add("write", lambda *a: self.toggle())
        self.v["area"].trace_add("write", lambda *a: self.liquid_default())
        self.toggle()
        modal(self, app)

    def combo(self, key, values, width=14):
        return ttk.Combobox(self.body, textvariable=self.v[key], values=values,
                            width=width, state="readonly")

    def money_label(self, parent):
        return tk.Label(parent, text=self.app.db.currency() or "", bg=BG, fg=CHARCOAL,
                        font=(self.app.family, 11, "bold"))

    def money_box(self, key):
        """A price box with the Settings currency symbol in front of it."""
        fr = tk.Frame(self.body, bg=BG)
        self.money_label(fr).pack(side="left", padx=(0, 4))
        ttk.Entry(fr, textvariable=self.v[key], width=12).pack(side="left")
        return fr

    def pair(self, num_key, combo_key, values, label, hint=None, money=False):
        fr = tk.Frame(self.body, bg=BG)
        if money:
            self.money_label(fr).pack(side="left", padx=(0, 4))
        ttk.Entry(fr, textvariable=self.v[num_key], width=12).pack(side="left")
        self.combo_in(fr, combo_key, values)
        if hint:
            tk.Label(fr, text="  " + hint, bg=BG, fg=STEEL,
                     font=(self.app.family, 10)).pack(side="left")
        return fr

    @staticmethod
    def weight_unit_var(item, kind):
        """Unit box for a can weight. An old entry that has a weight but no unit stays blank,
        so the person has to pick one (nothing is guessed)."""
        if item and item.get(kind + "_weight") is not None:
            return tk.StringVar(value=item.get(kind + "_weight_unit") or "")
        return tk.StringVar(value="g")

    def hinted(self, widget_cls, key, width, hint):
        fr = tk.Frame(self.body, bg=BG)
        widget_cls(fr, textvariable=self.v[key], width=width).pack(side="left")
        tk.Label(fr, text="  " + hint, bg=BG, fg=STEEL,
                 font=(self.app.family, 10)).pack(side="left")
        return fr

    # ---- 0.3.9 ---------------------------------------------------------------
    def allergen_box(self):
        """Allergens: a typeable box (e.g. "Milk, Wheat") with a Pick list of the U.S. Big 9.
        Ticking one adds it, unticking takes it out; anything you typed yourself stays."""
        fr = tk.Frame(self.body, bg=BG)
        self.allergen_entry = ttk.Entry(fr, textvariable=self.v["allergens"], width=30)
        self.allergen_entry.pack(side="left")
        mb = ttk.Menubutton(fr, text="Big 9 ▾", style="Small.TButton")
        menu = tk.Menu(mb, tearoff=0, font=(self.app.family, 11))
        self.allergen_checks = {}
        for name in rules.BIG_9:
            var = tk.BooleanVar(value=False)
            self.allergen_checks[name] = var
            menu.add_checkbutton(label=name, variable=var,
                                 command=lambda n=name: self.toggle_allergen(n))
        menu.configure(postcommand=self.sync_allergen_checks)
        mb.configure(menu=menu)
        mb.pack(side="left", padx=(8, 0))
        self.allergen_menu = menu
        tk.Label(fr, text="  pick or type, comma-separated", bg=BG, fg=STEEL,
                 font=(self.app.family, 10)).pack(side="left")
        return fr

    def sync_allergen_checks(self):
        have = rules.split_allergens(self.v["allergens"].get())
        for name, var in self.allergen_checks.items():
            var.set(name in have)

    def toggle_allergen(self, name):
        have = rules.split_allergens(self.v["allergens"].get())
        if name in have:
            have.remove(name)
        else:
            have.append(name)
        self.v["allergens"].set(rules.join_allergens(have))
        self.sync_allergen_checks()

    # ---- 0.3.6 ---------------------------------------------------------------
    def pack_size_box(self):
        """Pack size: pick a common size or type your own. Picking one with an amount fills
        Purchase Weight or Volume when that box is still empty."""
        fr = tk.Frame(self.body, bg=BG)
        # 0.3.8: a long list scrolls (14 at a time) so it never runs off the screen
        # 0.3.9: the same standard unit list as every other unit box (no sizes built in)
        cb = ttk.Combobox(fr, textvariable=self.v["pack_size"], values=rules.PACK_SIZE_LABELS,
                          width=16, height=len(rules.PACK_SIZE_LABELS))
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.fill_from_pack_size())
        self.pack_cb = cb
        self.pack_hint = tk.Label(fr, text="  what each unit is: pick one or type your own", bg=BG, fg=STEEL,
                                  font=(self.app.family, 10))
        self.pack_hint.pack(side="left")
        self._suggested = None
        self._picked = False
        self.v["pack_count"].trace_add("write", lambda *a: self.refill_from_pack_count())
        # 0.3.9: a size you type yourself (not on the list) never fills anything in
        self.v["pack_size"].trace_add("write", lambda *a: self.v["pack_size"].get() in
                                      rules.PACK_SIZE_LABELS or setattr(self, "_picked", False))
        return fr

    def liquid_default(self):
        """0.3.7: a Chemical (or Bar) item is bought by the litre, so an empty Purchase Weight
        or Volume switches its unit to L (and back to kg for food) instead of leaving kg."""
        if (self.v["purchase_weight"].get() or "").strip():
            return
        liquid = self.v["area"].get() in LIQUID_AREAS
        cur = self.v["weight_unit"].get()
        if liquid and cur in ("", "kg"):
            self.v["weight_unit"].set("L")
        elif not liquid and cur in ("", "L"):
            self.v["weight_unit"].set("kg")

    def pack_count_value(self):
        try:
            pc = float(self.v["pack_count"].get())
            return pc if pc > 0 else None
        except (TypeError, ValueError):
            return None

    def fill_from_pack_size(self):
        """Picking a size from the list SUGGESTS Purchase Weight or Volume (the amount and
        its unit). Both stay free: change either one afterwards and nothing snaps back, and
        the unit list is never cut down. A case uses the Pack Count (12 x 750 mL); a case
        with no Pack Count yet says to type it. Typing your own size never changes anything."""
        self._picked = True
        label = self.v["pack_size"].get()
        pc = self.pack_count_value()
        if rules.is_case_pack(label) and self.v["unit"].get() in ("", "each"):
            self.v["unit"].set("case")
        got = rules.pack_size_amount(label, self.v["unit"].get(), pc)
        if got:
            self.v["purchase_weight"].set(fmt_num(got[0]))
            self.v["weight_unit"].set(got[1])
            self._suggested = (fmt_num(got[0]), got[1])
            self.pack_hint.config(text="  suggested Purchase Weight or Volume (change it freely)",
                                  fg=STEEL)
        elif rules.is_case_pack(label) and rules.pack_size_each(label):
            self._suggested = None
            self.pack_hint.config(text="  type the Pack Count (how many in the case)",
                                  fg="#9A6700")
        else:
            self._suggested = None
            self.pack_hint.config(text="  what each unit is: pick one or type your own", fg=STEEL)

    def refill_from_pack_count(self):
        """A case size follows the Pack Count, but only while Purchase Weight or Volume is
        still the suggestion (or empty). A number you typed yourself is never overwritten."""
        if not getattr(self, "_picked", False):   # 0.3.9: typing alone never fills
            return
        label = self.v["pack_size"].get()
        if not (rules.pack_size_each(label) and
                (rules.is_case_pack(label) or self.v["unit"].get() in ("case", "half case"))):
            return
        now = ((self.v["purchase_weight"].get() or "").strip(), self.v["weight_unit"].get())
        if now[0] and now != self._suggested:
            return
        self.fill_from_pack_size()

    def show_pour(self):
        """Live 'Cost per Pour' on a Bar item, worked out from what is typed (not saved yet)."""
        if not hasattr(self, "pour_info"):
            return
        if self.v["area"].get() != "Bar":
            self.pour_info.config(text="")
            return
        from .db import clean_item
        data = {k: var.get() for k, var in self.v.items()}
        data["description"] = (data.get("description") or "").strip() or "This item"
        try:
            item = clean_item(data)
            p = costing.pour_cost(self.app.db, item)
        except (ValueError, costing.CostError, units.UnitError):
            self.pour_info.config(text="needs a price and a volume bought")
            return
        txt = f"= {self.app.money(p['cost'])} a pour"
        if p["pours"]:
            txt += f", {units.fmt(round(p['pours'], 1))} pours"
        self.pour_info.config(text=txt)

    def build_sds_row(self, show):
        """Make the SDS row when the item is a Chemical; remove it for any other area."""
        if show and self.sds_widgets is None:
            lab = tk.Label(self.body, text=title_case("SDS sheet"), bg=BG, fg=CHARCOAL,
                           font=(self.app.family, 11))
            lab.grid(row=self.sds_row_at, column=0, sticky="nw", pady=3, padx=(0, 14))
            fr = tk.Frame(self.body, bg=BG)
            fr.grid(row=self.sds_row_at, column=1, sticky="w", pady=3)
            ttk.Entry(fr, textvariable=self.v["sds"], width=46).pack(anchor="w")
            tk.Label(fr, text="Paste the web link to the sheet (from the maker or the vendor). "
                     "Inventory > Export SDS List prints them all.", bg=BG, fg=STEEL,
                     font=(self.app.family, 9), wraplength=420,
                     justify="left").pack(anchor="w")
            self.sds_widgets = (lab, fr)
        elif not show and self.sds_widgets is not None:
            for w in self.sds_widgets:
                w.destroy()
            self.sds_widgets = None

    def show_par_unit(self):
        unit = self.v["unit"].get()
        self.par_unit.config(text=f"{unit}  (the item's unit)" if unit else "")

    def combo_in(self, fr, key, values):
        unit_combo(fr, self.v[key], values, width=8).pack(side="left", padx=(8, 0))

    def field(self, label, widget, group=None):
        lab = tk.Label(self.body, text=title_case(label), bg=BG, fg=CHARCOAL, font=(self.app.family, 11))
        lab.grid(row=self.row, column=0, sticky="w", pady=3, padx=(0, 14))
        widget.grid(row=self.row, column=1, sticky="w", pady=3)
        if group == "p":
            self.purchased_rows.append((lab, widget))
        elif group == "h":
            self.house_rows.append((lab, widget))
        elif group == "bar":
            self.bar_rows.append((lab, widget))
        elif group == "chem":
            self.chem_rows.append((lab, widget))
        self.row += 1
        return lab

    def toggle(self):
        house = rules.is_house_made(self.v["area"].get())
        for lab, w in self.purchased_rows:
            (lab.grid_remove if house else lab.grid)()
            (w.grid_remove if house else w.grid)()
        for lab, w in self.house_rows:
            (lab.grid if house else lab.grid_remove)()
            (w.grid if house else w.grid_remove)()
        area = self.v["area"].get()
        for lab, w in self.bar_rows:
            (lab.grid if area == "Bar" else lab.grid_remove)()
            (w.grid if area == "Bar" else w.grid_remove)()
        self.build_sds_row(area == "Chemical")
        self.show_pour()
        linked = house and self.linked_recipe_id() is not None
        for w in self.cost_row.winfo_children():
            w.configure(state=("disabled" if linked else
                               ("readonly" if isinstance(w, ttk.Combobox) else "normal")))
        self.note.config(text=(
            ("House-Made items have no par. The cost per L or kg comes from the\n"
             "linked recipe: its food total ÷ its batch yield." if linked else
             "House-Made items have no par. Link a recipe to work out the cost,\n"
             "or type the cost per L or kg.") if house else
            "Par is optional. Leave it blank for no par. An item is flagged LOW\n"
            "only when a par is set and on hand is below it."))

    def update_case_units(self):
        """Every unit box uses the same master list. A unit that cannot convert is caught
        on Save, with a plain message, rather than hidden."""
        values = list(units.STANDARD_UNITS)
        self.case_cb.configure(values=values, height=len(values))

    def linked_recipe_id(self):
        lab = self.link_var.get()
        if lab in self.recipe_labels[1:]:
            return self.recipes[self.recipe_labels.index(lab) - 1]["id"]
        return None

    def save(self):
        lab = (self.link_var.get() or "").strip()
        if lab and lab not in self.recipe_labels:
            messagebox.showerror(
                "Cannot save",
                f"There is no recipe called '{lab}'. Type a name to search, "
                "then pick one from the list.", parent=self)
            return
        data = {k: var.get() for k, var in self.v.items()}
        data["allergen"] = bool(rules.split_allergens(data.get("allergens")))   # 0.3.9
        data["recipe_id"] = self.linked_recipe_id()
        try:
            if self.item:
                self.app.db.update_item(self.item["id"], data)
            else:
                self.app.db.add_item(data)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        self.destroy()
        self.on_saved()
