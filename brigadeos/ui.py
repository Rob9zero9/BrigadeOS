# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Tkinter screens: home and inventory (step 1)."""
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

from . import __version__, backup, costing, purchase, rules, units
from .db import Database
from .labels import title_case  # noqa: F401
from .ui_common import StripedTreeview, hop_button  # noqa: F401
from .ui_common import set_heading  # noqa: F401
from . import ui_common
from .ui_common import center_dialog
from .ui_common import (closed_type_to_jump, parse_number, ALLERGEN_FG, BG, CHARCOAL, DISABLED_FG, LOW_BG, LOW_FG, STEEL,
                        focus_list, install_keys, keep_selection, modal, money_text, release_grab,
                        restore_selection,
                        restore_grab, searchable_combo, unit_combo)
from .ui_common import confirm, row_menu


# 0.3.28: light gray tint on the focused Home button (locked Dec 23, 2026), in place of
# the dotted keyboard-focus outline.
HOME_FOCUS_TINT = "#E8E8E9"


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


# 0.3.24: remember the main window size, position and maximized state between launches.
WINDOW_GEOMETRY_KEY = "main_window_geometry"
TASKBAR_MARGIN = 48     # leave room for the Windows taskbar at the bottom of the screen
TITLEBAR_MARGIN = 32    # leave room for the title bar above the window


def parse_window_geometry(text):
    """Read the saved setting. Returns dict(w, h, x, y, maximized) or None."""
    import json
    if not text:
        return None
    try:
        d = json.loads(text)
        return {"w": int(d["w"]), "h": int(d["h"]), "x": int(d["x"]), "y": int(d["y"]),
                "maximized": bool(d.get("maximized", False))}
    except (ValueError, TypeError, KeyError):
        return None


def clamp_window_geometry(w, h, x, y, screen_w, screen_h, min_w=640, min_h=480):
    """Keep a saved window fully on the usable screen: never wider or taller than the
    screen (minus the taskbar), never off the left/top, and never so low that the bottom
    edge sits behind the taskbar. Also copes with a monitor setup that changed."""
    screen_w = max(int(screen_w), min_w)
    screen_h = max(int(screen_h), min_h)
    usable_h = max(min_h, screen_h - TASKBAR_MARGIN)
    w = max(min_w, min(int(w), screen_w))
    h = max(min_h, min(int(h), usable_h - TITLEBAR_MARGIN))
    x = max(0, min(int(x), screen_w - w))
    y = max(0, min(int(y), usable_h - h - TITLEBAR_MARGIN))
    return w, h, x, y


def format_window_geometry(w, h, x, y):
    """Tk geometry string; negative positions (monitors left of / above the main one) too."""
    return f"{int(w)}x{int(h)}{'+' if x >= 0 else ''}{int(x)}{'+' if y >= 0 else ''}{int(y)}"


class App(tk.Tk):
    def __init__(self, db=None):
        # 0.3.28: on Windows, give the process its own AppUserModelID before the Tk
        # window exists, so the Windows 11 taskbar treats it as BrigadeOS and not Python.
        # Does nothing on Linux or macOS.
        from .winicon import set_windows_app_id
        set_windows_app_id()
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
        self._last_normal_geom = None
        self.restore_window_geometry()
        self.protocol("WM_DELETE_WINDOW", self.close_app)
        self.after(50, self.start)

    # -- 0.3.24: remember window size, position and maximized state --
    def restore_window_geometry(self):
        saved = parse_window_geometry(self.db.get_setting(WINDOW_GEOMETRY_KEY))
        if not saved:
            return
        try:
            w, h, x, y = clamp_window_geometry(
                saved["w"], saved["h"], saved["x"], saved["y"],
                self.winfo_screenwidth(), self.winfo_screenheight(),
                min_w=min(900, self.winfo_screenwidth()), min_h=min(560, self.winfo_screenheight()))
            self.geometry(format_window_geometry(w, h, x, y))
            self._last_normal_geom = (w, h, x, y)
            if saved["maximized"]:
                self.after(60, self._maximize)
        except (tk.TclError, ValueError):
            pass

    def _maximize(self):
        try:
            self.state("zoomed")
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)
            except tk.TclError:
                pass

    def _is_maximized(self):
        try:
            if self.state() == "zoomed":
                return True
        except tk.TclError:
            pass
        try:
            return bool(self.attributes("-zoomed"))
        except tk.TclError:
            return False

    def save_window_geometry(self):
        try:
            maximized = self._is_maximized()
            if maximized and self._last_normal_geom:
                w, h, x, y = self._last_normal_geom
            elif maximized:
                w, h = self.fit_size(self.winfo_screenwidth(), self.winfo_screenheight())
                x, y = 0, 0
            else:
                # the real on-screen position of the window frame, title bar included
                w, h = self.winfo_width(), self.winfo_height()
                x = self.winfo_rootx()
                y = max(0, self.winfo_rooty() - TITLEBAR_MARGIN)
            import json
            self.db.set_setting(WINDOW_GEOMETRY_KEY, json.dumps(
                {"w": int(w), "h": int(h), "x": int(x), "y": int(y), "maximized": maximized}))
        except Exception:
            pass    # remembering the window is never worth blocking a close

    def close_app(self):
        self.save_window_geometry()
        self.destroy()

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
                # default= gives the main window AND every child Toplevel popup the toque
                ico = os.path.join(folder, "brigadeos.ico")
                if os.path.exists(ico):
                    self.iconbitmap(default=ico)
        except (tk.TclError, OSError):
            self._icons = []          # no icon is not worth stopping the app for
        if sys.platform == "win32":
            # 0.3.28: also put the toque straight on the real Win32 top-level window
            # (Tk's wrapper) with WM_SETICON, and again once the window is shown, so the
            # Windows 11 taskbar picks up the toque instead of the Python icon.
            self._set_windows_taskbar_icon()

    def _windows_ico_path(self):
        import os
        return os.path.join(os.path.dirname(__file__), "assets", "icon", "brigadeos.ico")

    def _apply_windows_taskbar_icon(self, _event=None):
        """Windows only: WM_SETICON on the top-level window. Never raises."""
        import sys
        if sys.platform != "win32":
            return False
        try:
            from .winicon import apply_windows_taskbar_icon
            return apply_windows_taskbar_icon(self, self._windows_ico_path())
        except Exception:
            return False

    def _set_windows_taskbar_icon(self):
        """Windows only: apply the taskbar icon now, after pending window setup, when the
        window is first shown (<Map>), and shortly after start."""
        import sys
        if sys.platform != "win32":
            return
        self._apply_windows_taskbar_icon()
        try:
            self.update_idletasks()
        except tk.TclError:
            pass
        self._apply_windows_taskbar_icon()
        try:
            self.bind("<Map>", self._on_map_windows_taskbar_icon, add="+")
            self.bind("<Destroy>", self._cancel_windows_taskbar_icon, add="+")
            self._win_icon_after = self.after(300, self._apply_windows_taskbar_icon)
        except tk.TclError:
            pass

    def _cancel_windows_taskbar_icon(self, event=None):
        """Drop the delayed icon refresh if the window closes first."""
        if event is not None and getattr(event, "widget", self) is not self:
            return
        after_id = getattr(self, "_win_icon_after", None)
        if after_id:
            try:
                self.after_cancel(after_id)
            except tk.TclError:
                pass
            self._win_icon_after = None

    def _on_map_windows_taskbar_icon(self, event=None):
        # <Map> on the main window also reaches it from child widgets; only act for itself.
        if event is not None and getattr(event, "widget", self) is not self:
            return
        self._apply_windows_taskbar_icon()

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
        # 0.3.12: a little less padding so all 9 buttons, the name and the backup reminder
        # fit a 1024x768 window without cutting off the top of the wordmark
        # 0.3.17: 5 (was 7) so the 11th button (Catering) fits with the name and reminder
        # 0.3.23: 4 (was 5) so the 12th button (Prime Cost & P&L) fits 1024x768 cleanly
        # 0.3.28: the focused Home button gets a light gray tint instead of the dotted
        # keyboard-focus outline. The outline is drawn in focuscolor, so focuscolor is set
        # to the same tint and the outline blends into the button. Only the Home button
        # styles change; other buttons keep their usual focus outline.
        st.configure("Menu.TButton", font=(f, 14), padding=(18, 4), anchor="w",
                     background="#FFFFFF", foreground=CHARCOAL, borderwidth=1,
                     relief="solid", bordercolor="#C9CDD2", focuscolor=HOME_FOCUS_TINT)
        st.map("Menu.TButton",
               background=[("disabled", "#ECEEF0"), ("focus", HOME_FOCUS_TINT),
                           ("active", "#E6E9EC")],
               foreground=[("disabled", DISABLED_FG)])
        st.configure("MenuWide.TButton", font=(f, 14), padding=(18, 4), anchor="center",
                     background="#FFFFFF", foreground=CHARCOAL, borderwidth=1,
                     relief="solid", bordercolor="#C9CDD2", focuscolor=HOME_FOCUS_TINT)
        st.map("MenuWide.TButton",
               background=[("disabled", "#ECEEF0"), ("focus", HOME_FOCUS_TINT),
                           ("active", "#E6E9EC")],
               foreground=[("disabled", DISABLED_FG)])
        st.configure("TButton", padding=(12, 6), background="#E6E9EC")
        st.map("TButton", background=[("active", "#D8DCE0")])
        st.configure("Small.TButton", padding=(5, 3), font=(f, 10))
        # The Method step buttons (Add Step, Insert Above, Edit, Remove, Up, Down) share half
        # the page; tighter side padding keeps all six on screen in a 900-wide window.
        st.configure("StepBar.TButton", padding=(1, 3), font=(f, 10))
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
LOGO_OS_FG = "#8B1E2D"   # 0.3.19: deep crimson "OS" (picked Dec 9). Logo only, not buttons.


class Wordmark(tk.Frame):
    """'BrigadeOS' as one name: dark charcoal 'Brigade', deep crimson 'OS' (0.3.19; was gray)."""
    def __init__(self, parent, family, size=44):
        super().__init__(parent, bg=BG)
        font = (family, size, "bold")
        tk.Label(self, text="Brigade", font=font, fg=CHARCOAL, bg=BG, bd=0,
                 padx=0, pady=0).pack(side="left")
        self.os_label = tk.Label(self, text="OS", font=font, fg=LOGO_OS_FG, bg=BG, bd=0,
                                 padx=0, pady=0)
        self.os_label.pack(side="left")


class SetupDialog(tk.Toplevel):
    """First run only. Pick your currency. It can be changed later in Settings."""
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        # 0.3.22: hidden while it is built, then placed in the middle of the main window
        # before it is shown, so on Windows it no longer opens in the top-left corner.
        self.withdraw()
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
        center_dialog(self, app)
        self.deiconify()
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
                 bg=BG).pack(pady=(2, 14))
        # 0.3.25: two-column Home layout with wide How to Use button across the bottom.
        grid = tk.Frame(center, bg=BG)
        grid.pack()
        built_map = dict(rules.MENU)
        self.menu_buttons = []
        left_btns, right_btns = [], []

        def _make_btn(label, row, col, colspan=1, style="Menu.TButton", width=26):
            built = built_map.get(label, True)
            text = label if built else f"{label}   (not built yet)"
            btn = ttk.Button(grid, text=text, style=style, width=width,
                             state="normal" if built else "disabled",
                             command=(lambda l=label: self.open(l)) if built else None)
            padx = (0, 6) if (col == 0 and colspan == 1) else ((6, 0) if col == 1 else (0, 0))
            btn.grid(row=row, column=col, columnspan=colspan, sticky="ew", padx=padx, pady=3)
            btn.bind("<Down>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
            btn.bind("<Up>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])
            btn.bind("<Return>", lambda e: e.widget.invoke())
            return btn

        for r_idx, label in enumerate(rules.HOME_LEFT):
            b = _make_btn(label, r_idx, 0)
            left_btns.append(b)
            self.menu_buttons.append(b)
        for r_idx, label in enumerate(rules.HOME_RIGHT):
            b = _make_btn(label, r_idx, 1)
            right_btns.append(b)
            self.menu_buttons.append(b)
        for lb, rb in zip(left_btns, right_btns):
            lb.bind("<Right>", lambda e, t=rb: (t.focus_set(), "break")[1])
            rb.bind("<Left>", lambda e, t=lb: (t.focus_set(), "break")[1])
        bottom_row = max(len(rules.HOME_LEFT), len(rules.HOME_RIGHT))
        self.menu_buttons.append(
            _make_btn(rules.HOME_BOTTOM, bottom_row, 0, colspan=2,
                      style="MenuWide.TButton", width=54)
        )
        grid.columnconfigure(0, weight=1, uniform="homecol")
        grid.columnconfigure(1, weight=1, uniform="homecol")
        self.menu_buttons[0].focus_set()          # arrow keys and Enter work straight away
        msg = backup.reminder(app.db)
        if msg:
            note = tk.Label(center, text=msg, font=(app.family, 10), fg=LOW_FG, bg=BG,
                            cursor="hand2", wraplength=420, justify="center")
            note.pack(pady=(10, 0))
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
        elif label == "Menu":
            from .ui_menu import MenuScreen
            self.app.show(MenuScreen)
        elif label == "Inventory Count":
            from .ui_count import CountScreen
            self.app.show(CountScreen)
        elif label == "Order Sheet":
            from .ui_count import OrderScreen
            self.app.show(OrderScreen)
        elif label == "Nutrition":
            from .ui_nutrition import NutritionScreen
            self.app.show(NutritionScreen)
        elif label == "Baker's Percentage":
            from .ui_bakers import BakersScreen
            self.app.show(BakersScreen)
        elif label == "Recipe Book":
            from .ui_recipes import RecipeBookScreen
            self.app.show(RecipeBookScreen)
        elif label == "Catering":
            from .ui_catering import CateringScreen
            self.app.show(CateringScreen)
        elif label == "Prime Cost & P&L":
            from .ui_pl import PLScreen
            self.app.show(PLScreen)
        elif label == "Settings & Backup":
            self.app.show(self.settings_cls())
        elif label == "How to Use BrigadeOS":
            from .ui_help import HowToScreen
            self.app.show(HowToScreen)


# ----------------------------------------------------------------------
COLUMNS = [            # 0.3.14: sized so nothing in a cell is cut off; on a 1024 px
    ("n", "#", 34, "e"),                       # 0.3.16: row position only (1, 2, 3 ...), not an ID
    ("description", "Description", 150, "w"),  # window the table scrolls sideways (as in 0.3.13)
    ("allergens", "Allergens", 86, "w"),       # 0.3.9: short list, e.g. "Milk, Wheat"
    ("vendor", "Vendor", 86, "w"),
    ("on_hand", "On hand", 70, "e"),
    ("unit", "Unit", 60, "w"),
    ("par", "Par", 40, "e"),
    ("case", "Vendor sells by", 174, "e"),     # 1 cs (6 #10 cn × 2,890 g); 0.3.16: 18 px to the #
    ("cost", "Price / cost", 90, "e"),
    ("per_unit", "Price / unit", 92, "e"),     # 0.3.14: shorter header (was Price per unit)
    ("unit_cost", "Unit Cost", 104, "e"),       # 0.3.14: EP cost per g / mL / oz / ea / slc
    ("pour", "Cost per Pour", 200, "e"),       # Bar tab only (0.3.6; 0.3.14 wider)
    ("sds", "SDS", 80, "center"),               # Chemical tab only (0.3.6; 0.3.28 wider for "None Yet")
    ("yield", "Yield %", 70, "e"),              # 0.3.14: where Status was (low rows stay red)
]
HEADING_PAD = 20       # 0.3.14: header padding (the whole header always shows)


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
        ttk.Button(top, text="Recipes ›", command=self.show_recipes).pack(side="left")
        # 0.3.13: the same quick hops on every main screen
        self.cost_btn = hop_button(top, app, "cost")
        self.cost_btn.pack(side="left", padx=(8, 0))
        self.menu_btn = hop_button(top, app, "menu")
        self.menu_btn.pack(side="left", padx=(8, 0))
        # 0.3.14: Yields and Export SDS List live in one Tools menu, after Menu ›
        self.tools_btn = ttk.Menubutton(top, text="Tools ▾", style="TButton")
        self.tools_menu = tk.Menu(self.tools_btn, tearoff=0, font=(app.family, 11))
        self.tools_menu.add_command(label="Yields", command=self.open_yields)
        self.tools_menu.add_command(label="Export SDS List", command=self.export_sds)
        # Conversion Quick Reference: read-only look-up sheet
        self.tools_menu.add_command(label="Conversion Quick Reference...",
                                    command=self.open_conversions)
        # 0.3.21: Daily Pull Sheet, a log of what was pulled from storage (never changes On Hand)
        self.tools_menu.add_command(label="Daily Pull Sheet...", command=self.open_pull_sheet)
        # 0.3.31: Contacts, one list for vendors, supervisors, staff, service companies and others
        self.tools_menu.add_command(label="Contacts...", command=self.open_contacts)
        self.tools_btn["menu"] = self.tools_menu
        self.tools_btn.pack(side="left", padx=(8, 0))

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=(12, 8))
        # Allergen reminder sits on the tab row, right side, above Price / Cost and
        # Price per Unit, so the top bar stays clear on a 1024-wide window.
        self.allergen_note = tk.Label(self, text="Check the vendor label for allergens.",
                                      font=(app.family, 11), fg=ALLERGEN_FG, bg=BG)
        def _place_allergen(_e=None):
            if not self.nb.winfo_ismapped():
                return
            self.allergen_note.place(in_=self.nb, relx=1.0, x=-8, y=6, anchor="ne")
            self.allergen_note.lift()
        self._place_allergen = _place_allergen
        self.nb.bind("<Configure>", _place_allergen, add="+")
        self.nb.bind("<Map>", _place_allergen, add="+")
        self.bind("<Map>", _place_allergen, add="+")
        self.trees = {}
        self.rows = {}
        for area in rules.AREAS:
            page = tk.Frame(self.nb, bg=BG)
            self.nb.add(page, text=area)
            tree = StripedTreeview(page, columns=[c[0] for c in COLUMNS], show="headings",
                                selectmode="browse")
            for key, title, width, anchor in COLUMNS:
                set_heading(tree, key, title, width, anchor, stretch=(key == "description"),
                            pad=HEADING_PAD)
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
        self.totals_lab = tk.Label(bar, text="", font=(app.family, 11, "bold"),
                                   fg=CHARCOAL, bg=BG)
        self.totals_lab.pack(side="left", padx=(18, 0))
        self.hint = tk.Label(bar, text="", font=(app.family, 10), fg=STEEL, bg=BG)
        self.hint.pack(side="right")
        self.refresh()
        self.after_idle(self._place_allergen)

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

    def show_recipes(self):
        """Jump to Recipe Manager (the same list Home > Recipe Manager opens)."""
        from .ui_recipes import RecipeListScreen
        self.app.show(RecipeListScreen, "recipe")

    def open_yields(self):
        """0.3.6: Inventory > Yields, the trim and cooked yield reference list."""
        from .ui_yields import YieldsScreen
        self.app.show(YieldsScreen)

    def open_conversions(self):
        """Inventory > Tools > Conversion Quick Reference: a read-only look-up sheet."""
        from .ui_conversions import ConversionScreen
        self.app.show(ConversionScreen)

    def open_contacts(self):
        """0.3.31: Inventory > Tools > Contacts (vendors, supervisors, staff, service, other)."""
        from .ui_contacts import ContactsScreen
        self.app.show(ContactsScreen)

    def open_pull_sheet(self):
        """0.3.21: Inventory > Tools > Daily Pull Sheet (a log only)."""
        from .ui_pulls import PullSheetScreen
        self.app.show(PullSheetScreen)

    def refresh(self, keep_item=None):
        """keep_item: an item id to select (after Edit / Add), instead of the top row."""
        db, app = self.app.db, self.app
        kept = keep_selection(self.trees)
        for tree in self.trees.values():
            tree.delete(*tree.get_children())
        self.rows = {}
        counts = {}
        for item in db.list_items():
            tree = self.trees[item["area"]]
            counts[item["area"]] = n = counts.get(item["area"], 0) + 1     # 0.3.16: the # column
            tags = []
            if rules.is_house_made(item["area"]):
                c, b, linked = costing.effective_house_cost(db, item)
                cost = "" if c is None else f"{app.money(c)}/{b}"
                if linked:
                    cost = (cost + " (recipe)") if cost else "set recipe yield"
                per_unit, status = "", ""
                unit_cost = purchase.small_unit_text(db, item, app.db.currency()) \
                    if item.get("recipe_id") or item.get("cost_per") is not None else ""
                par = "—"
                case = ""
                vendor = ""
                yld = ""
                pour = sds_txt = ""
            else:
                cost = app.money(item["price"])
                per_unit = purchase.price_per_unit_text(item, app.db.currency())
                unit_cost = purchase.small_unit_text(db, item, app.db.currency())
                par = fmt_num(item["par"])
                case = purchase.vendor_sells_text(item)
                vendor = item["vendor"] or ""
                yld = fmt_num(item["yield_pct"])
                pour = (costing.pour_text(db, item, app.money)
                        if item["area"] == "Bar" else "")
                from . import sds as _sds
                # 0.3.8: just "Link" when a web link is saved, else blank.
                # 0.3.28: a Chemical item with no SDS saved says "None Yet". Other areas
                # do not show the SDS column and stay blank. An older attached SDS file
                # (0.3.6) is still saved, so it stays blank rather than "None Yet".
                sds_ref = (item.get("sds") or "").strip()
                if _sds.is_link(sds_ref):
                    sds_txt = "Link"
                elif item["area"] == "Chemical" and not sds_ref:
                    sds_txt = "None Yet"
                else:
                    sds_txt = ""
                status = ""
                if rules.is_low(item):
                    status = "LOW"              # 0.3.14: no Status column; the row is red
                    tags.append("low")
            iid = tree.insert("", "end", iid=str(item["id"]), tags=tags, values=(
                n, item["description"], item.get("allergens") or "", vendor, fmt_num(item["on_hand"]), item["unit"],
                par, case, cost, per_unit, unit_cost, pour, sds_txt, yld))
            self.rows[item["id"]] = item
        restore_selection(self.trees, kept)
        if keep_item is not None:
            item = self.rows.get(int(keep_item))
            if item is not None:
                if item["area"] != self.current_area():
                    # the Storage Area was changed: follow the item to its tab
                    self.nb.select(rules.AREAS.index(item["area"]))
                tree = self.trees[item["area"]]
                tree.selection_set(str(item["id"]))
                tree.focus(str(item["id"]))
                tree.see(str(item["id"]))
        self.update_empty_hint()
        self.update_totals()
        focus_list(self.trees[self.current_area()])

    def update_empty_hint(self):
        area = self.current_area()
        n = len(self.trees[area].get_children())
        self.hint.config(text="" if n else f"No items in {area} yet. Click Add Item.")
        self.update_totals()

    def update_totals(self):
        """Bottom bar: this tab's on-hand value, and the all-inventory total."""
        if not hasattr(self, "totals_lab"):
            return
        cur = self.app.db.currency()
        tot = purchase.inventory_totals(self.app.db)
        area = self.current_area()
        self.totals_lab.config(
            text=f"{area}: {rules.format_money(tot[area], cur)}    "
                 f"All Inventory: {rules.format_money(tot['all'], cur)}")

    def selected_id(self):
        tree = self.trees[self.current_area()]
        sel = tree.selection()
        return int(sel[0]) if sel else None

    def add(self):
        before = {i["id"] for i in self.app.db.list_items()}

        def added():
            new_ids = [i["id"] for i in self.app.db.list_items() if i["id"] not in before]
            self.refresh(keep_item=new_ids[-1] if new_ids else None)
        ItemDialog(self.app, self.current_area(), None, added)

    def edit(self):
        item_id = self.selected_id()
        if item_id is None:
            messagebox.showinfo("Edit", "Click an item first.", parent=self)
            return
        ItemDialog(self.app, self.current_area(), self.app.db.get_item(item_id),
                   lambda: self.refresh(keep_item=item_id))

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
            # 0.3.15: a new item starts with On Hand blank (like Par); blank saves as 0.
            # Edit Item still shows the real stored value.
            "on_hand": v("on_hand", ""),
            "unit": v("unit", "ea" if not item else ""),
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

        # 0.3.11: open an older item by dividing the stored TOTAL by the pack count
        # (never 12 x 3,000). A new item starts at pack count 1.
        bought = purchase.bought_as_from_item(item) if item else None
        if bought:
            self.v["pack_count"] = tk.StringVar(value=fmt_num(bought["count"]))
            self.v["pack_size"] = tk.StringVar(value=bought["pack_unit"] or "")
            # 0.3.14: Case Ct, the middle tier (1 cs x 6 cn x 2890 g)
            self.v["case_count"] = tk.StringVar(value=fmt_num(bought["case_count"] or 1))
            self.v["case_unit"] = tk.StringVar(value=bought["case_unit"] or "")
            self.v["each_size"] = tk.StringVar(
                value=fmt_num(bought["each_size"]) if bought["each_size"] else "")
            self.v["each_unit"] = tk.StringVar(
                value=bought["each_unit"] or ("L" if (item["area"] if item else area)
                                              in LIQUID_AREAS else "kg"))
        else:
            self.v["pack_count"] = tk.StringVar(value="1")
            self.v["pack_size"] = tk.StringVar(value="ea")
            self.v["case_count"] = tk.StringVar(value="1")
            self.v["case_unit"] = tk.StringVar(value="")
            self.v["each_size"] = tk.StringVar(value="")
            self.v["each_unit"] = tk.StringVar(
                value="L" if area in LIQUID_AREAS else "kg")
        if not item or item.get("yield_pct") is None:
            # the drawer shows 100; a blank file still costs as 100
            self.v["yield_pct"] = tk.StringVar(value=self.v["yield_pct"].get() or "100")

        self.body = tk.Frame(self, bg=BG)
        self.body.pack()
        self.purchased_rows, self.house_rows = [], []
        self.bar_rows, self.chem_rows = [], []
        self.row = 0

        # -- always visible top --
        top = tk.Frame(self.body, bg=BG)
        top.grid(row=self.row, column=0, columnspan=2, sticky="ew", pady=(0, 2))
        tk.Label(top, text="Description", bg=BG, fg=CHARCOAL,
                 font=(app.family, 11)).pack(side="left")
        ttk.Entry(top, textvariable=self.v["description"], width=28).pack(side="left", padx=(8, 16))
        tk.Label(top, text="Storage area", bg=BG, fg=CHARCOAL,
                 font=(app.family, 11)).pack(side="left")
        self.area_cb = ttk.Combobox(top, textvariable=self.v["area"], values=list(rules.AREAS),
                                    width=12, state="readonly")
        self.area_cb.pack(side="left", padx=(8, 0))
        self.row += 1
        self.field("Allergens", self.allergen_box())
        # 0.3.14: Vendor is a type-to-search list of the vendors already in the file; a new
        # name can still be typed.
        self.vendor_names = sorted({(i.get("vendor") or "").strip()
                                    for i in app.db.list_items() if (i.get("vendor") or "").strip()},
                                   key=str.lower)
        self.vendor_cb = searchable_combo(self.body, self.v["vendor"], self.vendor_names,
                                          width=36)
        self.field("Vendor", self.vendor_cb, "p")

        on_row = tk.Frame(self.body, bg=BG)
        ttk.Entry(on_row, textvariable=self.v["on_hand"], width=10).pack(side="left")
        unit_combo(on_row, self.v["unit"], units.STANDARD_UNITS, width=8).pack(side="left", padx=(6, 16))
        tk.Label(on_row, text="Par", bg=BG, fg=CHARCOAL, font=(app.family, 11)).pack(side="left")
        ttk.Entry(on_row, textvariable=self.v["par"], width=10).pack(side="left", padx=(6, 4))
        self.par_unit = tk.Label(on_row, text="", bg=BG, fg=CHARCOAL, font=(app.family, 11, "bold"))
        self.par_unit.pack(side="left")
        self.par_label = self.field("On hand", on_row)
        # children: on-hand entry, unit, "Par" label, par entry, par unit
        self.par_bits = list(on_row.winfo_children()[2:])
        self.v["unit"].trace_add("write", lambda *a: self.show_par_unit())
        self.show_par_unit()

        # -- 0.3.14: three-tier Bought As row --
        #   Purchased Pack  x  Case Ct  x  Unit Size   for  Price
        #   [1] [cs]           [6] [cn]    [2890] [g]       $ [29.50]
        bought_row = tk.Frame(self.body, bg=BG)
        small = (app.family, 9)
        heads = (("Purchased Pack", 0, 2), ("Case Ct", 3, 2), ("Unit Size", 6, 2),
                 ("Price", 10, 1))
        for text, col, span in heads:
            tk.Label(bought_row, text=text, bg=BG, fg=STEEL, font=small).grid(
                row=0, column=col, columnspan=span, sticky="w")
        self.pack_count_entry = ttk.Entry(bought_row, textvariable=self.v["pack_count"],
                                          width=5)
        self.pack_count_entry.grid(row=1, column=0, sticky="w")
        self.pack_cb = unit_combo(bought_row, self.v["pack_size"], rules.PACK_SIZE_LABELS, width=7)
        self.pack_cb.configure(state="normal")   # pick or type your own, as before
        # 0.3.15: with the list open, typed letters jump to the unit (like the other unit
        # drop-downs); closed, typing still takes your own pack size.
        self.pack_cb._jump_when_open = True
        # 0.3.17.1: closed too, a typed letter jumps to the unit (unless the box holds a
        # typed-in pack size that is not on the list). Widget bind runs before the class
        # bind that inserts the letter.
        self.pack_cb.bind("<KeyPress>", closed_type_to_jump, add="+")
        self.pack_cb.grid(row=1, column=1, sticky="w", padx=(4, 0))
        tk.Label(bought_row, text="×", bg=BG, fg=CHARCOAL, font=(app.family, 12)).grid(
            row=1, column=2, padx=6)
        self.case_count_entry = ttk.Entry(bought_row, textvariable=self.v["case_count"],
                                          width=5)
        self.case_count_entry.grid(row=1, column=3, sticky="w")
        self.case_cb = unit_combo(bought_row, self.v["case_unit"], [""] + units.CASE_CT_UNITS,
                                  width=7)
        self.case_cb.grid(row=1, column=4, sticky="w", padx=(4, 0))
        tk.Label(bought_row, text="×", bg=BG, fg=CHARCOAL, font=(app.family, 12)).grid(
            row=1, column=5, padx=6)
        self.each_entry = ttk.Entry(bought_row, textvariable=self.v["each_size"], width=7)
        self.each_entry.grid(row=1, column=6, sticky="w")
        self.each_cb = unit_combo(bought_row, self.v["each_unit"], units.STANDARD_UNITS,
                                  width=7)
        self.each_cb.grid(row=1, column=7, sticky="w", padx=(4, 0))
        tk.Label(bought_row, text="for", bg=BG, fg=CHARCOAL, font=(app.family, 11)).grid(
            row=1, column=8, padx=(10, 6))
        self.money_label(bought_row).grid(row=1, column=9, sticky="e", padx=(0, 3))
        self.price_entry = ttk.Entry(bought_row, textvariable=self.v["price"], width=9)
        self.price_entry.grid(row=1, column=10, sticky="w")
        # 0.3.17.1: Left / Right move box to box along the Bought As row, like Up / Down and
        # like the pick-only unit lists above (see ui_common.at_edge).
        for w in (self.pack_count_entry, self.pack_cb, self.case_count_entry, self.case_cb,
                  self.each_entry, self.each_cb, self.price_entry):
            w._field_arrows = True
        self.field("Bought as", bought_row, "p")

        # 0.3.13: no "Vendor Only Sells Full Packs" tick. The Order Sheet always orders whole
        # packs (what Bought as says: 1 case of 12 kg). Only an older typed case size that is
        # not just the pack itself is kept as it was.
        self._custom_case = False
        if item and item.get("vendor_case_amount"):
            same = (item.get("vendor_case_amount") == (item.get("pack_count") or 1)
                    and units.normalize(item.get("vendor_case_unit") or "")
                    == units.normalize((bought["pack_unit"] if bought else "") or ""))
            self._custom_case = not same
        self.pack_note = tk.Label(
            self.body, text="The Order Sheet orders whole packs, like the Bought as row says.",
            bg=BG, fg=STEEL, font=(app.family, 10), anchor="w")
        self.pack_note.config(text="Price is for the whole Purchased Pack. The Order Sheet "
                                   "orders whole packs. Case Ct 1 = just one inside.")
        self.field("", self.pack_note, "p")

        # Bar only: pour size, with the cost of one pour worked out as you type.
        pour = tk.Frame(self.body, bg=BG)
        ttk.Entry(pour, textvariable=self.v["pour_size"], width=10).pack(side="left")
        unit_combo(pour, self.v["pour_unit"], units.POUR_UNITS, width=8).pack(side="left",
                                                                            padx=(8, 0))
        self.pour_info = tk.Label(pour, text="", bg=BG, fg=STEEL, font=(app.family, 10))
        self.pour_info.pack(side="left", padx=(8, 0))
        self.field("Pour size", pour, "bar")
        for k in ("pour_size", "pour_unit", "price", "pack_count", "pack_size",
                  "case_count", "case_unit", "each_size", "each_unit", "yield_pct", "unit"):
            self.v[k].trace_add("write", lambda *a: self.show_pour())

        # Chemical SDS: built only while the area is Chemical (see toggle).
        self.sds_row_at = self.row
        self.sds_widgets = None
        self.row += 1

        # house-made-only
        self.recipes = app.db.list_recipes()
        self.recipe_labels = ["(none, type the cost)"] + [r["name"] for r in self.recipes]
        cur = 0
        if item and item.get("recipe_id"):
            ids = [r["id"] for r in self.recipes]
            if item["recipe_id"] in ids:
                cur = 1 + ids.index(item["recipe_id"])
        self.link_var = tk.StringVar(value=self.recipe_labels[cur])
        self.link_cb = searchable_combo(self.body, self.link_var, self.recipe_labels, width=30)
        self.field("Linked recipe", self.link_cb, "h")
        self.link_var.trace_add("write", lambda *a: self.toggle())
        self.cost_row = tk.Frame(self.body, bg=BG)
        self.cost_entry_row = self.pair("cost_per", "cost_basis", rules.COST_BASES, None,
                                        money=True, parent=self.cost_row)
        self.cost_entry_row.pack(in_=self.cost_row, side="left")
        self.cost_live = tk.Label(self.cost_row, text="", bg=BG, fg=CHARCOAL,
                                  font=(app.family, 11, "bold"))
        self.field("Cost per", self.cost_row, "h")

        # always-on live cost preview, right above Save / Cancel (and the drawer)
        self.preview = tk.Label(self.body, text="", bg=BG, fg=CHARCOAL,
                                font=(app.family, 11, "bold"), wraplength=780, justify="left",
                                anchor="w")
        self.preview.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(10, 2))
        self.preview_row = self.row
        self.row += 1
        for k in ("pack_count", "pack_size", "case_count", "case_unit", "each_size",
                  "each_unit", "price", "yield_pct", "drained_weight", "drained_weight_unit",
                  "net_weight", "net_weight_unit"):
            self.v[k].trace_add("write", lambda *a: self.show_preview())

        # collapsible drawer: hidden unless the item already has a yield, label or drained weight
        self.drawer_open = tk.BooleanVar(value=self._should_open_drawer(item))
        self.drawer_btn = ttk.Button(self.body, text="", command=self.toggle_drawer,
                                     style="Small.TButton")
        self.drawer_btn.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(4, 2))
        self.drawer_btn_row = self.row
        self.row += 1
        self.drawer = tk.Frame(self.body, bg=BG)
        self.drawer.grid(row=self.row, column=0, columnspan=2, sticky="ew")
        self.drawer_row = self.row
        self.row += 1
        drow = 0

        def dfield(label, widget):
            nonlocal drow
            tk.Label(self.drawer, text=title_case(label), bg=BG, fg=CHARCOAL,
                     font=(app.family, 11)).grid(row=drow, column=0, sticky="w",
                                                 pady=2, padx=(0, 14))
            widget.grid(row=drow, column=1, sticky="w", pady=2)
            drow += 1

        dfield("Yield %", self.hinted(ttk.Entry, "yield_pct", 10,
                                      "100 means nothing is thrown away; type 80 for 80%",
                                      parent=self.drawer))
        dfield("Label net weight", self.pair("net_weight", "net_weight_unit",
                                             units.WEIGHT_PICK, None,
                                             "what the label says one weighs, e.g. 1,000 g",
                                             parent=self.drawer))
        dfield("Drained weight", self.pair("drained_weight", "drained_weight_unit",
                                           units.WEIGHT_PICK, None,
                                           "for ONE can (inner unit), optional",
                                           parent=self.drawer))
        self.purchased_rows.append((self.drawer_btn, self.drawer))

        # 0.3.25: collapsible Nutrition section under the yield drawer (Inventory is the master).
        # Choices are held here and written together with the item when Save is clicked.
        self._nutr_pending = None      # None = unchanged, ("clear", None), ("usda"/"label", data)
        self.nutr_open = tk.BooleanVar(value=False)
        self.nutr_head = tk.Frame(self.body, bg=BG)
        self.nutr_head.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(2, 2))
        self.nutr_btn = ttk.Button(self.nutr_head, text="+  Nutrition",
                                   command=self.toggle_nutrition, style="Small.TButton")
        self.nutr_btn.pack(side="left")
        self.nutr_src_lbl = tk.Label(self.nutr_head, text="", bg=BG, fg=STEEL,
                                     font=(app.family, 10))
        self.nutr_src_lbl.pack(side="left", padx=(10, 0))
        self.row += 1
        self._build_nutrition_panel()
        self.nutr_panel.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(2, 4))
        self.row += 1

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
        self.show_preview()
        self.apply_drawer()
        self.refresh_nutrition()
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

    def pair(self, num_key, combo_key, values, label, hint=None, money=False, parent=None):
        fr = tk.Frame(parent or self.body, bg=BG)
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

    def hinted(self, widget_cls, key, width, hint, parent=None):
        fr = tk.Frame(parent or self.body, bg=BG)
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
        """An empty size-of-each unit follows the storage area: mL for Bar and Chemical, kg else."""
        if (self.v["each_size"].get() or "").strip():
            return
        liquid = self.v["area"].get() in LIQUID_AREAS
        cur = self.v["each_unit"].get()
        if liquid and cur in ("", "kg"):
            self.v["each_unit"].set("L")
        elif not liquid and cur in ("", "L"):
            self.v["each_unit"].set("kg")

    def pack_count_value(self):
        try:
            pc = parse_number(self.v["pack_count"].get())
            return pc if pc > 0 else None
        except (TypeError, ValueError):
            return None

    def fill_from_pack_size(self, _e=None):
        """Kept for older tests. The Bought-as row no longer fills a size from the pack unit."""
        return

    def refill_from_pack_count(self):
        return

    def _draft_item(self):
        """The item as typed, not yet saved, for the live preview and pour cost."""
        from .db import clean_item
        data = {k: var.get() for k, var in self.v.items()}
        data["description"] = (data.get("description") or "").strip() or "This item"
        if (data.get("each_size") or "").strip() or (data.get("case_unit") or "").strip():
            stored = purchase.store_bought_as(
                data.get("pack_count"), data.get("pack_size"), data.get("each_size"),
                data.get("each_unit"), data.get("price"), original=self.item,
                case_count=data.get("case_count") or "1", case_unit=data.get("case_unit"))
            data.update(stored)
        else:
            data["case_count"] = data["case_unit"] = None
        data.pop("each_size", None)
        data.pop("each_unit", None)
        return clean_item(data)

    def show_preview(self):
        if not hasattr(self, "preview"):
            return
        if rules.is_house_made(self.v["area"].get()):
            self.preview.config(text="")
            return
        try:
            item = self._draft_item()
            self.preview.config(text=purchase.live_cost_text(item, self.app.db.currency(),
                                                              self.app.db.display_system()))
        except (ValueError, units.UnitError, TypeError, KeyError):
            self.preview.config(text="")

    def show_pour(self):
        """Live 'Cost per Pour' on a Bar item, worked out from what is typed (not saved yet)."""
        if not hasattr(self, "pour_info"):
            return
        if self.v["area"].get() != "Bar":
            self.pour_info.config(text="")
            return
        try:
            item = self._draft_item()
            p = costing.pour_cost(self.app.db, item)
        except (ValueError, costing.CostError, units.UnitError, TypeError, KeyError):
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

    @staticmethod
    def _should_open_drawer(item):
        if not item:
            return False
        y = item.get("yield_pct")
        if y is not None and y != 100:
            return True
        return bool(item.get("net_weight") or item.get("drained_weight"))

    def toggle_drawer(self):
        self.drawer_open.set(not self.drawer_open.get())
        self.apply_drawer()

    def apply_drawer(self):
        if not hasattr(self, "drawer"):
            return
        house = rules.is_house_made(self.v["area"].get())
        open_ = self.drawer_open.get() and not house
        self.drawer_btn.config(
            text=("−  Yield %, Label Net Weight & Drained Weight" if open_
                  else "+  Yield %, Label Net Weight & Drained Weight"))
        if house:
            self.drawer_btn.grid_remove()
            self.drawer.grid_remove()
            return
        self.drawer_btn.grid()
        if open_:
            self.drawer.grid()
        else:
            self.drawer.grid_remove()

    # ---------------- 0.3.25: Nutrition section on Add / Edit Item ----------------
    NUTR_COLS = [
        ("kcal", "Calories"), ("protein", "Protein g"), ("fat", "Fat g"),
        ("carbs", "Carbs g"), ("sodium", "Sodium mg"),
    ]

    def _build_nutrition_panel(self):
        f = self.app.family
        p = self.nutr_panel = tk.Frame(self.body, bg=BG)
        tk.Label(p, text="Nutrition source", bg=BG, fg=CHARCOAL,
                 font=(f, 10)).grid(row=0, column=0, sticky="w", padx=(0, 14), pady=2)
        self.nutr_source = tk.Label(p, text="", bg=BG, fg=CHARCOAL, font=(f, 10), anchor="w")
        self.nutr_source.grid(row=0, column=1, columnspan=5, sticky="w", pady=2)
        self._nutr_low = LOW_FG

        tbl = tk.Frame(p, bg="#9AA3AB", padx=1, pady=1)
        tbl.grid(row=1, column=0, columnspan=6, sticky="w", pady=(2, 6))
        heads = ["Per 100 g"] + [h for _k, h in self.NUTR_COLS]
        self.nutr_cells = {}
        for c, h in enumerate(heads):
            tk.Label(tbl, text=h, bg="#E4E8EC", fg=CHARCOAL, font=(f, 9, "bold"),
                     width=14 if c == 0 else 11, padx=4, pady=2,
                     anchor="w" if c == 0 else "center").grid(
                row=0, column=c, sticky="nsew", padx=(0, 1), pady=(0, 1))
        tk.Label(tbl, text="", bg="white", width=14).grid(row=1, column=0, sticky="nsew",
                                                         padx=(0, 1))
        for c, (k, _h) in enumerate(self.NUTR_COLS, 1):
            lab = tk.Label(tbl, text="", bg="white", fg=CHARCOAL, font=(f, 10), width=11,
                           pady=2)
            lab.grid(row=1, column=c, sticky="nsew", padx=(0, 1) if c < 5 else 0)
            self.nutr_cells[k] = lab

        brow = tk.Frame(p, bg=BG)
        brow.grid(row=2, column=0, columnspan=6, sticky="w", pady=(2, 0))
        self.nutr_match_btn = ttk.Button(brow, text="Search USDA…",
                                         command=self.nutrition_match, style="Small.TButton",
                                         width=0)
        self.nutr_match_btn.pack(side="left")
        self.nutr_clear_btn = ttk.Button(brow, text="Clear Link", command=self.nutrition_clear,
                                         style="Small.TButton", width=0)
        self.nutr_clear_btn.pack(side="left", padx=(8, 0))
        self.nutr_label_btn = ttk.Button(brow, text="Enter from Label…",
                                         command=self.nutrition_label, style="Small.TButton",
                                         width=0)
        self.nutr_label_btn.pack(side="left", padx=(8, 0))
        self.nutr_note = tk.Label(
            p, bg=BG, fg=STEEL, font=(f, 9), anchor="w", justify="left",
            text=("Pick a USDA food or enter the label now. Nutrition is saved together "
                  "with the item when you click Save."))
        self.nutr_note.grid(row=3, column=0, columnspan=6, sticky="w", pady=(4, 0))

    def _nutrition_item(self):
        """The item as it stands in this window, with any nutrition choice not yet saved."""
        it = dict(self.item) if self.item else {}
        it["description"] = self.v["description"].get().strip() or it.get("description") or ""
        it["area"] = self.v["area"].get()
        it["unit"] = self.v["unit"].get()
        it["recipe_id"] = (self.linked_recipe_id()
                           if rules.is_house_made(it["area"]) else None)
        pend = self._nutr_pending
        if pend is not None:
            kind, d = pend
            for k in ("usda_fdc_id", "usda_description", "nutr_kcal", "nutr_protein",
                      "nutr_fat", "nutr_carbs", "nutr_sodium", "nutr_basis",
                      "nutr_grams_per_each", "nutr_grams_per_ml", "nutr_source",
                      "label_serving_mode", "label_serving_text", "label_serving_weight",
                      "label_serving_unit"):
                it[k] = None
            if kind == "usda":
                it.update({
                    "usda_fdc_id": d["fdc_id"], "usda_description": d["description"],
                    "nutr_kcal": d["kcal"], "nutr_protein": d["protein"],
                    "nutr_fat": d["fat"], "nutr_carbs": d["carbs"],
                    "nutr_sodium": d["sodium"], "nutr_basis": d["basis"],
                    "nutr_grams_per_each": d["grams_per_each"],
                    "nutr_grams_per_ml": d["grams_per_ml"], "nutr_source": "usda",
                })
            elif kind == "label":
                it.update({
                    "nutr_kcal": d["per100_kcal"], "nutr_protein": d["per100_protein"],
                    "nutr_fat": d["per100_fat"], "nutr_carbs": d["per100_carbs"],
                    "nutr_sodium": d["per100_sodium"], "nutr_basis": d["basis"],
                    "nutr_grams_per_each": d["grams_per_each"], "nutr_source": "label",
                    "label_serving_mode": d["serving_mode"],
                    "label_serving_text": d["serving_text"],
                    "label_serving_weight": d["serving_weight"],
                    "label_serving_unit": d["serving_unit"],
                })
        return it

    def toggle_nutrition(self):
        self.nutr_open.set(not self.nutr_open.get())
        self.refresh_nutrition()

    def refresh_nutrition(self):
        if not hasattr(self, "nutr_panel"):
            return
        from . import nutrition
        info = nutrition.item_nutrition(self.app.db, self._nutrition_item())
        status = info["status"]
        if status == "unlinked":
            src = "Not linked yet *"
        elif status == "linked":
            src = info["source_text"]
        else:
            src = info["source_text"]
        open_ = self.nutr_open.get()
        self.nutr_btn.config(text="−  Nutrition" if open_ else "+  Nutrition")
        self.nutr_src_lbl.config(text="" if open_ else src)
        self.nutr_source.config(text=src, fg=self._nutr_low if status == "unlinked" else CHARCOAL)
        vals = info["per_100g"]
        for k, lab in self.nutr_cells.items():
            v = vals.get(k) if vals else None
            if v is None:
                lab.config(text="")
            elif k == "kcal":
                lab.config(text=nutrition.fmt_kcal(v))
            elif k == "sodium":
                lab.config(text=nutrition.fmt_sodium(v))
            else:
                lab.config(text=nutrition.fmt_macro(v))
        prep = info["is_prep_linked"]
        if prep:
            self.nutr_match_btn.pack_forget()
            self.nutr_clear_btn.pack_forget()
            self.nutr_label_btn.pack_forget()
        else:
            self.nutr_match_btn.pack(side="left")
            linked = status in ("linked", "label")
            if linked:
                self.nutr_clear_btn.pack(side="left", padx=(8, 0))
            else:
                self.nutr_clear_btn.pack_forget()
            self.nutr_label_btn.config(
                text="Change Label…" if status == "label" else "Enter from Label…")
            self.nutr_label_btn.pack(side="left", padx=(8, 0))
        if self.item is None and not prep:
            self.nutr_note.grid()
        else:
            self.nutr_note.grid_remove()
        if open_:
            self.nutr_panel.grid()
        else:
            self.nutr_panel.grid_remove()

    def _nutrition_dialog_done(self, kind, data):
        self._nutr_pending = (kind, data)
        self.refresh_nutrition()

    def _open_nutrition_dialog(self, cls):
        dlg = cls(self, self._nutrition_item(), on_chosen=self._nutrition_dialog_done)
        self.wait_window(dlg)
        if self.winfo_exists() and not ui_common.HEADLESS_DIALOGS:
            try:
                self.grab_set()
            except tk.TclError:
                pass

    def nutrition_match(self):
        from .ui_nutrition import USDAMatchDialog
        self._open_nutrition_dialog(USDAMatchDialog)

    def nutrition_label(self):
        from .ui_nutrition import LabelEntryDialog
        self._open_nutrition_dialog(LabelEntryDialog)

    def nutrition_clear(self):
        from . import nutrition
        it = self._nutrition_item()
        info = nutrition.item_nutrition(self.app.db, it)
        if info["is_prep_linked"] or info["status"] not in ("linked", "label"):
            return
        kind = "label nutrition" if info["status"] == "label" else "USDA food link"
        if not confirm(
            self, "Clear nutrition link",
            f"Clear the {kind} for '{it['description']}'?\n\n"
            "Its nutrition numbers will go back to blank (not zero) when you click Save.",
        ):
            return
        self._nutr_pending = ("clear", None)
        self.refresh_nutrition()

    def _save_pending_nutrition(self, item_id):
        pend = self._nutr_pending
        if pend is None or item_id is None:
            return
        kind, d = pend
        if kind == "clear":
            self.app.db.clear_item_nutrition(item_id)
        elif kind == "usda":
            self.app.db.set_item_nutrition(item_id, **d)
        elif kind == "label":
            self.app.db.set_item_label_nutrition(item_id, **d)
        self._nutr_pending = None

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
        for w in getattr(self, "par_bits", []):
            w.pack_forget()
        if not house:
            # "Par" label, par entry, unit label — same order as built
            bits = list(getattr(self, "par_bits", []))
            if len(bits) >= 3:
                bits[0].pack(side="left", padx=(16, 4))
                bits[1].pack(side="left", padx=(0, 4))
                bits[2].pack(side="left")
            else:
                for w in bits:
                    w.pack(side="left", padx=(6, 4))
        area = self.v["area"].get()
        for lab, w in self.bar_rows:
            (lab.grid if area == "Bar" else lab.grid_remove)()
            (w.grid if area == "Bar" else w.grid_remove)()
        self.build_sds_row(area == "Chemical")
        self.show_pour()
        self.show_preview()
        self.apply_drawer()
        self.refresh_nutrition()
        if house:
            if hasattr(self, "preview"):
                self.preview.grid_remove()
        elif hasattr(self, "preview"):
            self.preview.grid()
        linked = house and self.linked_recipe_id() is not None
        self.show_linked_cost(linked)
        self.note.config(text=(
            ("House-Made items have no par. The cost per L or kg comes from the\n"
             "linked recipe: its food total ÷ its batch yield." if linked else
             "House-Made items have no par. Link a recipe to work out the cost,\n"
             "or type the cost per L or kg.") if house else
            "Par is optional. Leave it blank for no par. An item turns red (low)\n"
            "only when a par is set and on hand is below it."))

    def show_linked_cost(self, linked):
        """When a recipe is linked, show the live cost in the locked Cost Per area."""
        if not hasattr(self, "cost_live"):
            return
        if not linked:
            self.cost_live.pack_forget()
            self.cost_entry_row.pack(side="left")
            for w in self.cost_entry_row.winfo_children():
                try:
                    w.configure(state=("readonly" if isinstance(w, ttk.Combobox) else "normal"))
                except tk.TclError:
                    pass
            return
        self.cost_entry_row.pack_forget()
        self.cost_live.pack(side="left")
        data = {k: var.get() for k, var in self.v.items()}
        data["description"] = (data.get("description") or "").strip() or "This item"
        data["recipe_id"] = self.linked_recipe_id()
        data["area"] = rules.HOUSE_MADE
        try:
            from .db import clean_item
            item = clean_item(data)
            c, b = costing.linked_cost_display(self.app.db, item)
            self.cost_live.config(text=f"{self.app.money(c)} / {b}  (from recipe)")
        except (ValueError, costing.CostError, units.UnitError, TypeError, KeyError):
            self.cost_live.config(text="set the batch yield on the linked recipe")

    def update_case_units(self):
        return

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
        stored = purchase.store_bought_as(
            data.get("pack_count"), data.get("pack_size"), data.get("each_size"),
            data.get("each_unit"), data.get("price"), original=self.item,
            case_count=data.get("case_count") or "1", case_unit=data.get("case_unit"))
        data.update(stored)
        data.pop("each_size", None)
        data.pop("each_unit", None)
        if not rules.is_house_made(data.get("area") or ""):
            # 0.3.14: On Hand can be counted in the pack (1 bg), the Case Ct unit (1 btl) or
            # the inner unit (kg) -- anything the Bought As row can turn it into.
            from .db import clean_item
            try:
                problem = costing.on_hand_fit_problem(clean_item(dict(data)))
            except (ValueError, TypeError, KeyError, units.UnitError):
                problem = ""
            if problem:
                messagebox.showerror("Cannot save", problem, parent=self)
                return
        if not rules.is_house_made(data.get("area") or self.v["area"].get()):
            if self._custom_case and self.item and self.item.get("vendor_case_amount"):
                data["vendor_case_amount"] = self.item["vendor_case_amount"]
                data["vendor_case_unit"] = self.item["vendor_case_unit"]
            else:
                data["vendor_case_amount"] = ""
                data["vendor_case_unit"] = ""
        data["allergen"] = bool(rules.split_allergens(data.get("allergens")))
        data["recipe_id"] = self.linked_recipe_id()
        try:
            if self.item:
                self.app.db.update_item(self.item["id"], data)
                saved_id = self.item["id"]
            else:
                saved_id = self.app.db.add_item(data)
        except ValueError as e:
            messagebox.showerror("Cannot save", str(e), parent=self)
            return
        # 0.3.25: nutrition chosen in this window is saved together with the item.
        self._save_pending_nutrition(saved_id)
        self.destroy()
        self.on_saved()

