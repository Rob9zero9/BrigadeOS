# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""Settings & Backup screen (spec section 11)."""
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import backup, rules, units
from .labels import title_case  # noqa: F401
from .ui_common import BG, CHARCOAL, LOW_BG, LOW_FG, STEEL, confirm


CREDIT = "Cooked up by Robert & Grok Bot"


class SettingsScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=24, pady=16)
        self.app = app
        self.db = app.db
        f = app.family
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        from .ui import HomeScreen
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Settings & Backup", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)

        # 0.3.30: on a short window (Windows 125% scaling) the bottom of the Settings
        # card fell below the window. The two cards sit in a scrolling area that only
        # scrolls, and only shows its scroll bar, when they do not fit.
        holder = tk.Frame(self, bg=BG)
        holder.pack(fill="both", expand=True, pady=(14, 0))
        settings_canvas = tk.Canvas(holder, bg=BG, highlightthickness=0, bd=0)
        settings_sb = ttk.Scrollbar(holder, orient="vertical", command=settings_canvas.yview)
        settings_canvas.configure(yscrollcommand=settings_sb.set)
        settings_canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(settings_canvas, bg=BG)
        body_win = settings_canvas.create_window((0, 0), window=body, anchor="nw")
        self.settings_canvas = settings_canvas

        def fit_settings(_e=None):
            if not settings_canvas.winfo_exists():
                return
            cw, ch = settings_canvas.winfo_width(), settings_canvas.winfo_height()
            rh = body.winfo_reqheight()
            if rh > ch + 1:
                if not settings_sb.winfo_ismapped():
                    settings_sb.pack(side="right", fill="y")
                    cw = settings_canvas.winfo_width()
                settings_canvas.itemconfigure(body_win, width=cw, height=rh)
            else:
                if settings_sb.winfo_ismapped():
                    settings_sb.pack_forget()
                    cw = settings_canvas.winfo_width()
                settings_canvas.yview_moveto(0)
                settings_canvas.itemconfigure(body_win, width=cw, height=ch)
            settings_canvas.configure(scrollregion=(0, 0, cw, max(rh, ch)))
        self.fit_settings = fit_settings
        body.bind("<Configure>", fit_settings, add="+")
        settings_canvas.bind("<Configure>", fit_settings, add="+")

        def settings_wheel(e):
            if not settings_sb.winfo_ismapped():
                return
            step = -1 if (getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0) else 1
            settings_canvas.yview_scroll(step * 2, "units")
        self._settings_wheel = settings_wheel
        body.columnconfigure(0, weight=1, uniform="col")
        body.columnconfigure(1, weight=1, uniform="col")

        # ---- Settings ----------------------------------------------------
        left = self.card(body, "Settings", 0)
        self.name_var = tk.StringVar(value=self.db.restaurant_name())
        self.row_label(left, "Restaurant or kitchen name (optional)")
        name = ttk.Entry(left, textvariable=self.name_var, width=38)
        name.pack(anchor="w", pady=(2, 0))
        tk.Label(left, text="Prints at the top of the Recipe, Cost Card, Count and Order pages. "
                 "Leave blank for no name line.", bg="#FFFFFF", fg=STEEL, font=(f, 9),
                 wraplength=420, justify="left").pack(anchor="w", pady=(2, 12))
        name.bind("<FocusOut>", self.save_name)
        name.bind("<Return>", self.save_name)
        # 0.3.17: phone and email under the name on catering quotes and checklists
        self.row_label(left, "Phone and email for catering printouts (optional)")
        self.contact_var = tk.StringVar(value=self.db.business_contact())
        contact = ttk.Entry(left, textvariable=self.contact_var, width=38)
        contact.pack(anchor="w", pady=(2, 10))
        contact.bind("<FocusOut>", self.save_contact)
        contact.bind("<Return>", self.save_contact)

        self.row_label(left, "Currency")
        # 0.3.9: the list shows the sign AND the code (USD, CAD, AUD, NZD all use $)
        code = self.db.currency_code()
        self.cur_var = tk.StringVar(value=rules.currency_label(code) if code else "")
        cur_line = tk.Frame(left, bg="#FFFFFF")
        cur_line.pack(anchor="w", pady=(2, 0))
        self.cur_cb = ttk.Combobox(cur_line, textvariable=self.cur_var,
                                   values=rules.CURRENCY_LABELS, height=len(rules.CURRENCY_LABELS),
                                   width=26, state="readonly", font=(f, 11, "bold"))
        self.cur_cb.pack(side="left")
        # 0.3.9: the name and an example on their own line under the list
        self.cur_name = tk.Label(left, text="", bg="#FFFFFF", fg=CHARCOAL, font=(f, 10))
        self.cur_name.pack(anchor="w", pady=(2, 0))
        self.cur_cb.bind("<<ComboboxSelected>>", self.change_currency)
        self.show_currency_name()
        tk.Label(left, text="Used on every price, cost and printout. USD, CAD, AUD and NZD "
                 "all show as $ with two decimals, like $1,394.20. ₩ shows whole won, like "
                 "₩1,395 (no decimals, always rounded up so a plate is never under-costed). "
                 "If you change it, prices already typed are NOT converted: re-enter them "
                 "in the new currency.",
                 bg="#FFFFFF", fg=STEEL, font=(f, 9), wraplength=420,
                 justify="left").pack(anchor="w", pady=(2, 12))

        self.row_label(left, "Page size for printing and PDFs")
        self.page_var = tk.StringVar(value=self.db.page_size())
        cb = ttk.Combobox(left, textvariable=self.page_var, values=("A4", "Letter"), width=8,
                          state="readonly")
        cb.pack(anchor="w", pady=(2, 0))
        cb.bind("<<ComboboxSelected>>", self.save_page)
        tk.Label(left, text="Used whenever you print or save a PDF: recipes, cost cards, the "
                 "count sheet and the order sheet. A4 is the default. Change it here only.",
                 bg="#FFFFFF", fg=STEEL, font=(f, 9), wraplength=420, justify="left"
                 ).pack(anchor="w", pady=(2, 12))
        self.row_label(left, "Units on recipe and cost card pages")
        self.system_var = tk.StringVar(value=self.db.display_system())
        scb = ttk.Combobox(left, textvariable=self.system_var, values=units.DISPLAY_SYSTEMS,
                           width=8, state="readonly")
        scb.pack(anchor="w", pady=(2, 0))
        scb.bind("<<ComboboxSelected>>", self.save_system)
        self.system_cb = scb
        tk.Label(left, text="Metric by default. U.S. shows lb, oz, gal and fl oz. It sets the "
                 "Edit Item cost line and where a dish's Show units box starts. That only "
                 "changes the display, never your numbers.", bg="#FFFFFF",
                 fg=STEEL, font=(f, 9), wraplength=420, justify="left").pack(anchor="w", pady=(2, 0))
        tk.Label(left, text="All changes save as you make them.", bg="#FFFFFF", fg=STEEL,
                 font=(f, 9, "italic")).pack(anchor="w", pady=(14, 0))
        # 0.3.6 credit: small grey italics, lower right, one size smaller than the line above.
        self.credit = tk.Label(left, text=CREDIT, bg="#FFFFFF", fg=STEEL,
                               font=(f, 8, "italic"))
        self.credit.pack(side="bottom", anchor="e", pady=(6, 0))

        # ---- Backup ------------------------------------------------------
        right = self.card(body, "Backup", 1)
        self.banner = tk.Label(right, text="", bg=LOW_BG, fg=LOW_FG, font=(f, 11),
                               wraplength=420, justify="left", anchor="w", padx=10, pady=6)
        self.last = tk.Label(right, text="", bg="#FFFFFF", fg=CHARCOAL, font=(f, 12, "bold"),
                             anchor="w")
        self.last.pack(fill="x")
        self.folder_lbl = tk.Label(right, text="", bg="#FFFFFF", fg=STEEL, font=(f, 10),
                                   wraplength=420, justify="left", anchor="w")
        self.folder_lbl.pack(fill="x", pady=(6, 8))
        btns = tk.Frame(right, bg="#FFFFFF")
        btns.pack(fill="x")
        ttk.Button(btns, text="Back Up Now", command=self.back_up_now).pack(side="left")
        ttk.Button(btns, text="Change Folder…", command=self.change_folder).pack(side="left", padx=8)
        btns2 = tk.Frame(right, bg="#FFFFFF")
        btns2.pack(fill="x", pady=(6, 0))
        ttk.Button(btns2, text="Save to USB Stick or Other Folder…",
                   command=self.back_up_elsewhere).pack(side="left")
        tk.Label(right, text="A backup is a dated copy of your one data file. Nothing is sent "
                 "anywhere: no cloud, no network.", bg="#FFFFFF", fg=STEEL, font=(f, 9),
                 wraplength=420, justify="left").pack(anchor="w", pady=(8, 14))

        self.row_label(right, "Restore")
        rb = tk.Frame(right, bg="#FFFFFF")
        rb.pack(fill="x", pady=(2, 0))
        ttk.Button(rb, text="Restore from File…", command=self.restore_file).pack(side="left")
        ttk.Button(rb, text="Restore Point…",
                   command=self.restore_snapshot).pack(side="left", padx=8)
        tk.Label(right, text="Before anything is replaced you are asked to confirm, and a "
                 "safety copy of your current data is saved first.", bg="#FFFFFF", fg=STEEL,
                 font=(f, 9), wraplength=420, justify="left").pack(anchor="w", pady=(6, 0))
        self.snap_lbl = tk.Label(right, text="", bg="#FFFFFF", fg=STEEL, font=(f, 9),
                                 wraplength=420, justify="left", anchor="w")
        self.snap_lbl.pack(fill="x", pady=(10, 0))

        self.status = tk.Label(self, text="", bg=BG, fg=STEEL, font=(f, 10), anchor="w",
                               wraplength=1000, justify="left")
        self.status.pack(fill="x", side="bottom")

        def bind_wheel(w):
            if w.winfo_class() not in ("TCombobox", "TEntry", "Entry", "Text"):
                for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                    w.bind(seq, self._settings_wheel, add="+")
            for c in w.winfo_children():
                bind_wheel(c)
        bind_wheel(settings_canvas)
        bind_wheel(body)
        self.refresh()

    # ---- helpers --------------------------------------------------------
    def card(self, parent, title, col):
        f = self.app.family
        box = tk.Frame(parent, bg="#FFFFFF", padx=18, pady=14, highlightthickness=1,
                       highlightbackground="#D5D9DD")
        box.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 10, 0))
        tk.Label(box, text=title, bg="#FFFFFF", fg=CHARCOAL, font=(f, 15, "bold")).pack(
            anchor="w", pady=(0, 10))
        return box

    def row_label(self, parent, text):
        tk.Label(parent, text=title_case(text), bg="#FFFFFF", fg=CHARCOAL,
                 font=(self.app.family, 11, "bold")).pack(anchor="w")

    def say(self, text, bad=False):
        self.status.config(text=text, fg=LOW_FG if bad else STEEL)

    def refresh(self):
        db = self.db
        self.last.config(text="Last backup: " + backup.last_backup_text(db))
        if db.path == ":memory:":
            self.folder_lbl.config(text="This data is not saved in a file, so backup is off.")
            self.snap_lbl.config(text="")
        else:
            self.folder_lbl.config(text="Back Up Now saves to: " + backup.backup_folder(db))
            n = len(backup.list_snapshots(db))
            self.snap_lbl.config(text=f"Automatic restore points: {n} saved (one a day, the "
                                      f"newest {backup.KEEP_SNAPSHOTS} are kept) in "
                                      f"{backup.snapshot_dir(db)}")
        msg = backup.reminder(db)
        if msg:
            self.banner.config(text=msg)
            self.banner.pack(fill="x", before=self.last, pady=(0, 10))
        else:
            self.banner.pack_forget()

    # ---- settings -------------------------------------------------------
    def save_name(self, _e=None):
        if self.name_var.get().strip() != self.db.restaurant_name():
            self.db.set_restaurant_name(self.name_var.get())
            self.say("Restaurant name saved.")

    def save_contact(self, _e=None):
        if self.contact_var.get().strip() != self.db.business_contact():
            self.db.set_business_contact(self.contact_var.get())
            self.say("Phone and email saved.")

    def show_currency_name(self):
        """'Canadian dollar (CAD)   e.g. $1,394.20' next to the list."""
        code = rules.currency_code(self.cur_var.get())
        text = ""
        if code:
            text = (rules.currency_name(code) + "   e.g. " +
                    rules.format_money(1394.2, rules.CURRENCY_CODES[code][0]))
        self.cur_name.config(text=text)

    def change_currency(self, _e=None):
        """0.3.9: the box holds a list line ('$  CAD  Canadian dollar'); a sign or a code
        on its own works too."""
        old = self.db.currency_code()
        new = rules.currency_code(self.cur_var.get())
        if new is None or new == old:
            if old:
                self.cur_var.set(rules.currency_label(old))
            self.show_currency_name()
            return
        new_sign = rules.CURRENCY_CODES[new][0]
        self.cur_var.set(rules.currency_label(new))
        old_txt = f"{rules.CURRENCY_CODES[old][0]} {old}" if old else "(none)"
        warning = (f"Change the currency from {old_txt} to {new_sign} {new}?\n\n"
                   "Your existing prices are NOT converted. A price typed as 45.00 will "
                   f"simply show as {rules.format_money(45, new_sign)} ({new}).\n\n"
                   "After changing it, go through Inventory (item prices and House-Made "
                   "costs) and your Cost Cards (menu prices) and re-enter them in the new "
                   "currency.\n\nChange the currency?")
        if not confirm(self, "Change currency", warning):
            self.cur_var.set(rules.currency_label(old) if old else "")
            self.show_currency_name()
            self.say("Currency not changed.")
            return
        try:
            self.db.set_currency(new)
        except ValueError as e:
            self.cur_var.set(rules.currency_label(old) if old else "")
            self.show_currency_name()
            self.say(str(e), bad=True)
            return
        self.show_currency_name()
        self.say(f"Currency changed to {new}. Prices were not converted: re-enter them.")

    def save_page(self, _e=None):
        try:
            self.db.set_page_size(self.page_var.get())
            self.say(f"Page size saved: {self.page_var.get()}.")
        except ValueError as e:
            self.say(str(e), bad=True)

    def save_system(self, _e=None):
        try:
            self.db.set_display_system(self.system_var.get())
            self.say(f"Units saved: {self.system_var.get()}.")
        except ValueError as e:
            self.say(str(e), bad=True)

    # ---- backup ---------------------------------------------------------
    def back_up_now(self):
        try:
            path = backup.back_up_now(self.db)
        except backup.BackupError as e:
            self.say(str(e), bad=True)
            messagebox.showerror("Backup", str(e), parent=self)
            return
        self.say(f"Backup saved: {path}")
        self.refresh()

    def change_folder(self):
        start = backup.backup_folder(self.db)
        folder = filedialog.askdirectory(parent=self, title="Pick the backup folder",
                                         initialdir=start if os.path.isdir(start)
                                         else os.path.dirname(start), mustexist=False)
        if folder:
            backup.set_backup_folder(self.db, folder)
            self.say(f"Back Up Now will save to {folder}")
            self.refresh()

    def back_up_elsewhere(self):
        folder = filedialog.askdirectory(parent=self, title="Pick a folder or USB stick")
        if not folder:
            return
        try:
            path = backup.back_up_now(self.db, folder)
        except backup.BackupError as e:
            self.say(str(e), bad=True)
            messagebox.showerror("Backup", str(e), parent=self)
            return
        self.say(f"Backup saved: {path}")
        self.refresh()

    def restore_file(self):
        folder = backup.backup_folder(self.db)
        self.pick_and_restore(folder)

    def restore_snapshot(self):
        self.pick_and_restore(backup.snapshot_dir(self.db))

    def pick_and_restore(self, start):
        path = filedialog.askopenfilename(
            parent=self, title="Pick a backup file", filetypes=[("BrigadeOS data", "*.db"),
                                                                ("All files", "*.*")],
            initialdir=start if os.path.isdir(start) else str(Path.home()))
        if path:
            self.restore_path(path)

    def restore_path(self, path):
        """Check the file, ask first, then restore. A safety copy is saved before anything
        is replaced."""
        try:
            backup.check_backup_file(self.db, path)
        except backup.BackupError as e:
            self.say(str(e), bad=True)
            messagebox.showerror("Restore", str(e), parent=self)
            return
        if not messagebox.askyesno(
                "Restore from backup",
                f"Replace ALL your current data with this backup?\n\n{os.path.basename(path)}\n\n"
                "Anything you entered since that backup will be gone from the app. "
                "A safety copy of your current data is saved first, so you can undo this.",
                icon="warning", default="no", parent=self):
            self.say("Restore cancelled. Nothing was changed.")
            return
        try:
            safety = backup.restore(self.db, path)
        except backup.BackupError as e:
            self.say(str(e), bad=True)
            messagebox.showerror("Restore", str(e), parent=self)
            return
        if self.db.currency() is None:
            from .ui import SetupDialog
            SetupDialog(self.app)
        # 0.3.20: a Chef's Notes pad left open must not save its old notes over the restore
        from .ui_chef_notes import after_restore
        after_restore(self.app)
        self.app.show(SettingsScreen)
        self.app.current.say(f"Restored from {os.path.basename(path)}. "
                             f"Your previous data was saved first as {safety}")
