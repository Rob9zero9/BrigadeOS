# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.31: Contacts screen (Inventory > Tools > Contacts...) and the Add/Edit Contact box.

See contacts.py for the rules. The list is grouped: Pinned at the top, then Vendors (by
company, then name), Supervisors, Staff, Service and Other (by name). Click the
Pin column, or use the button in the details panel, to pin or unpin a contact.
"""
import os
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import contacts, pdf, rules
from .contacts import DASH, DAYS, PIN_MARK
from .ui_common import (BG, CHARCOAL, STEEL, StripedTreeview, center_dialog, confirm, modal,
                        row_menu, set_heading)

WHITE = "#FFFFFF"
EDGE = "#D5D9DD"
PANEL_W = 340
COLS = [  # key, heading, width, anchor
    ("pin", "Pin", 42, "center"),
    ("name", "Name", 170, "w"),
    ("company", "Company", 165, "w"),
    ("job_title", "Job title", 140, "w"),
    ("phone", "Phone", 90, "w"),
]


def money(db, v):
    return rules.format_money(v, db.currency()) if v is not None else ""


def row_texts(c, group=None):
    """The Name, Company and Job title cells: the same in every group."""
    return contacts.display_name(c), c["company"], c["job_title"]


class ContactsScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=14, pady=12)
        self.app = app
        self.db = app.db
        f = app.family
        self.family = f
        self.current_id = None

        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="\u2039 Inventory", command=self.back).pack(side="left")
        tk.Label(top, text="Contacts", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=14)
        ttk.Button(top, text="Print Phone List (PDF)", command=self.print_phone_list).pack(
            side="right")
        ttk.Button(top, text="Save PDF\u2026", command=self.save_pdf).pack(side="right", padx=6)

        srow = tk.Frame(self, bg=BG)
        srow.pack(fill="x", pady=(10, 8))
        tk.Label(srow, text="Search:", font=(f, 11), fg=CHARCOAL, bg=BG).pack(side="left")
        self.query = tk.StringVar()
        self.search_entry = ttk.Entry(srow, textvariable=self.query, font=(f, 11), width=30)
        self.search_entry.pack(side="left", padx=(8, 6), fill="x", expand=True)
        ttk.Button(srow, text="Clear", command=lambda: self.query.set("")).pack(side="left")
        self.count_lab = tk.Label(srow, text="", font=(f, 10), fg=STEEL, bg=BG)
        self.count_lab.pack(side="right", padx=(12, 0))

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(bottom, text="Add", command=self.add).pack(side="left")
        self.edit_btn = ttk.Button(bottom, text="Edit", command=self.edit)
        self.edit_btn.pack(side="left", padx=8)
        self.delete_btn = ttk.Button(bottom, text="Delete", command=self.delete)
        self.delete_btn.pack(side="left")
        self.status = tk.Label(bottom, text="", font=(f, 10), fg=STEEL, bg=BG)
        self.status.pack(side="left", padx=(14, 0))
        tk.Label(bottom, text="Saved on this PC and in every backup.", font=(f, 10), fg=STEEL,
                 bg=BG).pack(side="right")

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        self.tree = StripedTreeview(left, columns=[c[0] for c in COLS], show="headings",
                                    selectmode="browse")
        for key, title, width, anchor in COLS:
            set_heading(self.tree, key, title, width, anchor,
                        stretch=False, pad=12)
            self.tree.heading(key, anchor=anchor)
        self.tree.tag_configure("group", background="#E1E4E8", foreground=CHARCOAL,
                                font=(f, 11, "bold"))
        sb = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)

        def xset(first, last):
            # only shown when the columns are wider than the window
            if float(first) <= 0.0 and float(last) >= 1.0:
                hsb.grid_remove()
            else:
                hsb.grid()
            hsb.set(first, last)

        self.tree.configure(yscrollcommand=sb.set, xscrollcommand=xset)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        self.detail = tk.Frame(body, bg=WHITE, highlightthickness=1, highlightbackground=EDGE,
                               width=PANEL_W)
        self.detail.pack(side="right", fill="y", padx=(12, 0), before=left)  # keep its width
        self.detail.pack_propagate(False)
        self.list_sb = sb
        body.bind("<Configure>", self.fit_columns, add="+")

        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Button-1>", self.on_click)
        self.tree.bind("<Double-1>", self.on_double)
        self.tree.bind("<Return>", lambda e: self.edit())
        self.tree.bind("<Delete>", lambda e: self.delete())
        row_menu(self.tree, self.menu_entries)
        self.query.trace_add("write", lambda *a: self.refresh())
        self.search_entry.bind("<Escape>", lambda e: self.query.set(""))
        self.refresh()

    # ---- navigation -------------------------------------------------------------------
    def back(self):
        from .ui import InventoryScreen
        self.app.show(InventoryScreen)

    # ---- the list ---------------------------------------------------------------------
    def refresh(self, select_id=None):
        if select_id is None:
            select_id = self.current_id
        self.tree.delete(*self.tree.get_children())
        rows = self.db.list_contacts()
        shown = contacts.groups(rows, self.query.get())
        n = sum(len(cs) for _t, cs in shown)
        first = None
        for title, cs in shown:
            self.tree.insert("", "end", iid="g-" + title, values=("", title, "", "", ""),
                             tags=("group",))
            for c in cs:
                a, b, t = row_texts(c)
                self.tree.insert("", "end", iid=f"c{c['id']}", values=(
                    PIN_MARK if c["pinned"] else "", a, b, t, c["phone"] or DASH))
                if first is None:
                    first = c["id"]
        q = self.query.get().strip()
        if not rows:
            self.count_lab.config(text="No contacts yet")
        elif q:
            self.count_lab.config(text=f"{n} of {len(rows)} contacts")
        else:
            self.count_lab.config(text="1 contact" if n == 1 else f"{n} contacts")
        pick = select_id if select_id is not None and self.tree.exists(f"c{select_id}") \
            else first
        if pick is not None:
            self.tree.selection_set(f"c{pick}")
            self.tree.focus(f"c{pick}")
            self.tree.see(f"c{pick}")
        self.current_id = pick
        self.show_details(self.db.get_contact(pick) if pick is not None else None,
                          empty_list=not rows, no_match=bool(rows) and n == 0)

    def fit_columns(self, event=None):
        """Share the list's width among the columns when the window grows or shrinks.
        Narrow windows shorten the Job title heading to Title."""
        if event is None:
            return
        room = event.width - PANEL_W - 12 - self.list_sb.winfo_reqwidth() - 6
        fixed = {"pin": 42, "phone": 90}
        rest = max(room - sum(fixed.values()), 300)
        widths = dict(fixed)
        widths["name"] = int(rest * 0.36)
        widths["company"] = int(rest * 0.36)
        widths["job_title"] = rest - widths["name"] - widths["company"]
        for key, width in widths.items():
            if int(self.tree.column(key, "width")) != width:
                self.tree.column(key, width=width)
        self.tree.heading("job_title", text="Title" if room < 600 else "Job Title", anchor="w")

    def selected_id(self):
        sel = self.tree.selection()
        if sel and sel[0].startswith("c"):
            return int(sel[0][1:])
        return None

    def on_select(self, _e=None):
        sel = self.tree.selection()
        if sel and sel[0].startswith("g-"):
            self.tree.selection_remove(sel[0])
            if self.current_id is not None and self.tree.exists(f"c{self.current_id}"):
                self.tree.selection_set(f"c{self.current_id}")
            return
        cid = self.selected_id()
        if cid is None:
            return
        self.current_id = cid
        self.show_details(self.db.get_contact(cid))

    def on_click(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid.startswith("c") and self.tree.identify_column(e.x) == "#1":
            self.toggle_pin(int(iid[1:]))
            return "break"
        return None

    def on_double(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid.startswith("c") and self.tree.identify_column(e.x) != "#1":
            self.tree.selection_set(iid)
            self.edit()
        return "break"

    def toggle_pin(self, cid):
        c = self.db.get_contact(cid)
        if c is None:
            return
        self.db.set_contact_pinned(cid, not c["pinned"])
        self.refresh(select_id=cid)
        self.status.config(text=f"{contacts.display_name(c)} " + ("unpinned." if c["pinned"]
                                                   else "pinned to the top."))

    def menu_entries(self, iid):
        if not iid or iid.startswith("g-"):
            return [("Add", self.add)]
        c = self.db.get_contact(int(iid[1:]))
        pin = "Unpin" if c and c["pinned"] else "Pin to Top"
        return [("Edit", self.edit), ("Delete", self.delete),
                (pin, lambda: self.toggle_pin(int(iid[1:])))]

    # ---- details panel ----------------------------------------------------------------
    def show_details(self, c, empty_list=False, no_match=False):
        d = self.detail
        for w in d.winfo_children():
            w.destroy()
        f = self.family
        state = "normal" if c is not None else "disabled"
        self.edit_btn.configure(state=state)
        self.delete_btn.configure(state=state)
        inner = tk.Frame(d, bg=WHITE, padx=14, pady=10)
        inner.pack(fill="both", expand=True)
        self.detail_inner = inner

        def lab(parent, text, size=11, bold=False, fg=CHARCOAL, **kw):
            return tk.Label(parent, text=text, bg=WHITE, fg=fg,
                            font=(f, size, "bold") if bold else (f, size), **kw)

        if c is None:
            msg = ("No contacts yet. Press Add to put in your first vendor, supervisor, "
                   "staff member or service company." if empty_list else
                   "No contacts match the search." if no_match else "Pick a contact.")
            lab(inner, msg, 11, fg=STEEL, wraplength=PANEL_W - 32, justify="left",
                anchor="nw").pack(fill="x")
            return
        h = tk.Frame(inner, bg=WHITE)
        h.pack(fill="x")
        lab(h, contacts.display_name(c), 16, True, anchor="w", wraplength=PANEL_W - 130,
            justify="left").pack(side="left")
        ttk.Button(h, text="Pinned" if c["pinned"] else "Pin to Top", style="Small.TButton",
                   command=lambda: self.toggle_pin(c["id"])).pack(side="right")
        lab(inner, c["type"] + ("  \u00b7  Pinned" if c["pinned"] else ""), 10, fg=STEEL,
            anchor="w").pack(fill="x", pady=(0, 6))

        def pairs(items):
            g = tk.Frame(inner, bg=WHITE)
            g.pack(fill="x")
            g.columnconfigure(1, weight=1)
            for r, (k, v) in enumerate(items):
                lab(g, k, 10, fg=STEEL, anchor="nw").grid(row=r, column=0, sticky="nw",
                                                          pady=2, padx=(0, 10))
                lab(g, v or DASH, 11, anchor="w", justify="left",
                    wraplength=PANEL_W - 150).grid(row=r, column=1, sticky="w", pady=2)

        pairs([("Company", c["company"]), ("Job title", c["job_title"]),
               ("Phone", c["phone"]),
               ("Email", c["email"])])
        if c["type"] == "Vendor":
            ttk.Separator(inner).pack(fill="x", pady=8)
            lab(inner, "Ordering details", 12, True, anchor="w").pack(fill="x", pady=(0, 3))
            pairs([("Account number", c["account_number"]),
                   ("Order days", contacts.days_text(c["order_days"])),
                   ("Delivery days", contacts.days_text(c["delivery_days"])),
                   ("Order cutoff", c["order_cutoff"]),
                   ("Minimum order", money(self.db, c["minimum_order"]))])
        ttk.Separator(inner).pack(fill="x", pady=8)
        lab(inner, "Notes", 12, True, anchor="w").pack(fill="x", pady=(0, 3))
        lab(inner, c["notes"] or DASH, 11, anchor="nw", justify="left",
            wraplength=PANEL_W - 32).pack(fill="x")

    # ---- add, edit, delete ------------------------------------------------------------
    def add(self):
        return ContactDialog(self, None)

    def edit(self):
        cid = self.selected_id() or self.current_id
        if cid is None:
            return None
        return ContactDialog(self, cid)

    def delete_question(self, c):
        msg = f"Delete {contacts.display_name(c)}?"
        if c["type"] == "Vendor":
            items, buys, others = self.db.vendor_use_counts(c)
            if items or buys:
                who = contacts.vendor_sort_name(c)
                used = []
                if items:
                    used.append(f"{items} inventory item" + ("s" if items != 1 else ""))
                if buys:
                    used.append(f"{buys} Purchase Log entr" + ("ies" if buys != 1 else "y"))
                msg += (f" {' and '.join(used)} use {who}. Those vendor names will stay "
                        "as they are.")
                if others:
                    msg += (f" {others} other vendor contact" + ("s" if others != 1 else "")
                            + " for it will stay too.")
        return msg

    def delete(self):
        cid = self.selected_id() or self.current_id
        if cid is None:
            return False
        c = self.db.get_contact(cid)
        if c is None:
            return False
        if not confirm(self, "Delete Contact", self.delete_question(c)):
            return False
        order = [int(i[1:]) for i in self.tree.get_children() if i.startswith("c")]
        at = order.index(cid) if cid in order else -1
        self.db.delete_contact(cid)
        nxt = None
        rest = [i for i in order if i != cid]
        if rest:
            nxt = rest[min(at, len(rest) - 1)] if at >= 0 else rest[0]
        self.current_id = nxt
        self.refresh(select_id=nxt)
        self.status.config(text=f"{contacts.display_name(c)} deleted.")
        return True

    def contact_saved(self, cid):
        c = self.db.get_contact(cid)
        if c is None:
            return
        if self.query.get().strip() and not any(
                cid == x["id"] for _t, cs in contacts.groups(self.db.list_contacts(),
                                                             self.query.get()) for x in cs):
            self.query.set("")
        self.refresh(select_id=cid)
        self.status.config(text=f"{contacts.display_name(c)} saved.")

    # ---- phone list -------------------------------------------------------------------
    def write_pdf(self, path):
        pdf.phone_list_pdf(self.db, path)

    def save_pdf(self):
        from pathlib import Path
        downloads = Path.home() / "Downloads"
        path = filedialog.asksaveasfilename(
            parent=self, title="Save the Phone List", defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialdir=str(downloads if downloads.is_dir() else Path.home()),
            initialfile="Phone List.pdf")
        if path:
            try:
                self.write_pdf(path)
            except OSError as e:
                messagebox.showerror("Save PDF", "Could not save the PDF there "
                                     f"({e.strerror or 'the file cannot be written'}). "
                                     "Pick another folder.", parent=self)
                return None
            self.status.config(text=f"Phone List saved: {path}")
        return path

    def print_phone_list(self):
        from .ui_recipes import open_file
        if not self.db.list_contacts():
            self.status.config(text="No contacts yet. Press Add first.")
            return None
        path = os.path.join(tempfile.gettempdir(), "Phone List.pdf")
        try:
            self.write_pdf(path)
            open_file(path)  # opens in the PDF viewer, where you press Print
        except OSError as e:
            messagebox.showerror("Print Phone List", "Could not open the page to print "
                                 f"({e.strerror or 'no PDF viewer found'}). Use Save PDF\u2026 "
                                 "and open the file yourself.", parent=self)
            return None
        self.status.config(text="Phone List opened. It leaves out account numbers and notes.")
        return path


class ContactDialog(tk.Toplevel):
    """Add Contact (contact_id None) or Edit Contact. Save and Cancel; Cancel changes nothing."""

    def __init__(self, screen, contact_id=None):
        super().__init__(screen.app)
        self.screen, self.app = screen, screen.app
        self.db = screen.db
        self.contact_id = contact_id
        f = self.app.family
        c = self.db.get_contact(contact_id) if contact_id is not None else None
        self.original = c
        title = "Edit Contact" if c else "Add Contact"
        self.title(title)
        self.configure(bg=BG, padx=18, pady=14)
        self.resizable(False, False)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(3, weight=1)
        cur = self.db.currency() or ""

        tk.Label(self, text=title, font=(f, 16, "bold"), fg=CHARCOAL, bg=BG).grid(
            row=0, column=0, columnspan=4, sticky="w")
        self.required_lab = tk.Label(self, text="Only Name and Type are required.",
                                     font=(f, 10), fg=STEEL, bg=BG)
        self.required_lab.grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 8))
        self.vars = {}

        def lab(parent, r, col, text, **kw):
            tk.Label(parent, text=text, bg=parent.cget("bg"), fg=CHARCOAL, font=(f, 11)).grid(
                row=r, column=col, sticky=kw.pop("sticky", "w"),
                padx=(0 if col == 0 else 12, 8), pady=4, **kw)

        def var(key, value):
            v = tk.StringVar(value="" if value is None else str(value))
            self.vars[key] = v
            return v

        def entry(parent, r, col, key, value, span=1, width=18):
            e = ttk.Entry(parent, textvariable=var(key, value), font=(f, 11), width=width)
            e.grid(row=r, column=col + 1, columnspan=span, sticky="ew", pady=4)
            return e

        g = c or {}
        lab(self, 2, 0, "Name:")
        self.name_entry = entry(self, 2, 0, "name", g.get("name"))
        lab(self, 2, 2, "Type:")
        self.vars["type"] = tk.StringVar(value=g.get("type") or "Vendor")
        self.type_cb = ttk.Combobox(self, textvariable=self.vars["type"], values=contacts.TYPES,
                                    font=(f, 11), width=14, state="readonly")
        self.type_cb.grid(row=2, column=3, sticky="ew", pady=4)
        self.type_cb.bind("<<ComboboxSelected>>", self.on_type_picked)
        lab(self, 3, 0, "Company:")
        entry(self, 3, 0, "company", g.get("company"))
        lab(self, 3, 2, "Job title:")
        entry(self, 3, 2, "job_title", g.get("job_title"))
        lab(self, 4, 0, "Phone:")
        entry(self, 4, 0, "phone", g.get("phone"))
        lab(self, 4, 2, "Email:")
        self.email_entry = entry(self, 4, 2, "email", g.get("email"), width=28)
        lab(self, 5, 0, "Notes:", sticky="nw")
        self.notes = tk.Text(self, wrap="word", height=2, width=40, font=(f, 11), fg=CHARCOAL,
                             bg=WHITE, relief="solid", bd=1, padx=6, pady=4,
                             highlightthickness=0)
        self.notes.grid(row=5, column=1, columnspan=3, sticky="ew", pady=4)
        self.notes.insert("1.0", g.get("notes") or "")
        self.pin_var = tk.BooleanVar(value=bool(g.get("pinned")))
        ttk.Checkbutton(self, text="Pin to Top", variable=self.pin_var).grid(
            row=6, column=1, columnspan=3, sticky="w", pady=(2, 8))

        v = tk.Frame(self, bg=WHITE, highlightthickness=1, highlightbackground=EDGE,
                     padx=12, pady=8)
        v.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(2, 0))
        v.columnconfigure(1, weight=1)
        self.vendor_box = v
        tk.Label(v, text="Vendor ordering details", font=(f, 12, "bold"), fg=CHARCOAL,
                 bg=WHITE).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        lab(v, 1, 0, "Account number:")
        ttk.Entry(v, textvariable=var("account_number", g.get("account_number")),
                  font=(f, 11), width=18).grid(row=1, column=1, sticky="w", pady=4)
        st = ttk.Style(self)
        st.configure("White.TCheckbutton", background=WHITE)
        st.map("White.TCheckbutton", background=[("active", WHITE)])
        self.day_vars = {}
        for r, key, text in ((2, "order_days", "Order days:"),
                             (3, "delivery_days", "Delivery days:")):
            lab(v, r, 0, text)
            fr = tk.Frame(v, bg=WHITE)
            fr.grid(row=r, column=1, sticky="w", pady=4)
            saved = contacts.days_list(g.get(key))
            for day in DAYS:
                dv = tk.BooleanVar(value=day in saved)
                self.day_vars[key, day] = dv
                ttk.Checkbutton(fr, text=day, variable=dv, style="White.TCheckbutton").pack(
                    side="left", padx=(0, 7))
        lab(v, 4, 0, "Order cutoff time:")
        cf = tk.Frame(v, bg=WHITE)
        cf.grid(row=4, column=1, sticky="ew", pady=4)
        ttk.Entry(cf, textvariable=var("order_cutoff", g.get("order_cutoff")), font=(f, 11),
                  width=10).pack(side="left")
        tk.Label(cf, text=f"Minimum order ({cur}):" if cur else "Minimum order:", bg=WHITE,
                 fg=CHARCOAL, font=(f, 11)).pack(side="left", padx=(18, 8))
        m = g.get("minimum_order")
        if m is not None and cur in rules.WHOLE_CURRENCIES and float(m).is_integer():
            m = str(int(m))
        elif m is not None:
            m = f"{m:.2f}"
        ttk.Entry(cf, textvariable=var("minimum_order", m), font=(f, 11), width=10).pack(
            side="left")
        tk.Label(v, text="These fields hide when the contact type is not Vendor. "
                 "Anything typed here is kept.", font=(f, 10), fg=STEEL, bg=WHITE).grid(
                     row=5, column=0, columnspan=2, sticky="w", pady=(5, 0))

        self.msg = tk.Label(self, text="", bg=BG, fg="#8A1C12", font=(f, 10), justify="left",
                            wraplength=620)
        self.msg.grid(row=8, column=0, columnspan=4, sticky="w")
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        ttk.Button(bar, text="Save", command=self.save).pack(side="right")
        ttk.Button(bar, text="Cancel", command=self.destroy).pack(side="right", padx=(0, 8))
        self.show_vendor_fields()
        self.entries = self.find_entries(self)
        for e in self.entries:
            e.bind("<FocusOut>", lambda ev, e=e: self.show_entry_start(e), add="+")
            e.bind("<Map>", lambda ev, e=e: self.show_entry_start(e), add="+")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        center_dialog(self, self.app)
        modal(self, self.app)
        self.name_entry.focus_set()
        for e in self.entries:
            self.show_entry_start(e)
        self.clear_type_selection()
        self.type_cb.bind("<Map>", lambda e: self.clear_type_selection(), add="+")

    @staticmethod
    def find_entries(parent):
        found = []
        for w in parent.winfo_children():
            if w.winfo_class() in ("TEntry", "Entry", "TCombobox"):
                found.append(w)
            found.extend(ContactDialog.find_entries(w))
        return found

    @staticmethod
    def show_entry_start(e):
        """Show the beginning of a long value (an email, say) when the box is not being
        typed in, or when the dialog opens. The saved text and the cursor stay as they are."""
        try:
            e.xview_moveto(0)
        except tk.TclError:
            pass            # the dialog is closing

    def on_type_picked(self, _e=None):
        self.show_vendor_fields()
        self.clear_type_selection()

    def clear_type_selection(self):
        """Windows highlights the Type text after a pick. Clear it, now and once more after
        Tk's own drop-down handling, and keep the box pick-only (grey)."""
        def clear():
            try:
                self.type_cb.selection_clear()
            except tk.TclError:
                pass        # the dialog is closing
        clear()
        self.after_idle(clear)

    def show_vendor_fields(self):
        if self.vars["type"].get() == "Vendor":
            self.vendor_box.grid()
            self.required_lab.config(
                text="Name and Type are required. For a vendor with no rep, type just the Company.")
        else:
            self.vendor_box.grid_remove()
            self.required_lab.config(text="Only Name and Type are required.")

    def values(self):
        data = {k: v.get() for k, v in self.vars.items()}
        data["notes"] = self.notes.get("1.0", "end-1c")
        data["pinned"] = self.pin_var.get()
        for key in ("order_days", "delivery_days"):
            data[key] = [d for d in DAYS if self.day_vars[key, d].get()]
        return data

    def save(self):
        data = self.values()
        try:
            row = contacts.clean_contact(data)
        except ValueError as e:
            self.msg.config(text=str(e))
            return False
        same = self.db.contacts_named_like(contacts.display_name(row), skip_id=self.contact_id)
        if same:
            where = same[0]["company"]
            who = f" ({where})" if where else ""
            if not confirm(self, "Same Name", f"A contact named {contacts.display_name(same[0])} already "
                           f"exists{who}. Save another contact with this name?"):
                return False
        cid = self.db.save_contact(row, self.contact_id)
        self.destroy()
        self.screen.contact_saved(cid)
        return True
