# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.17: the Catering page. Tabs: Event | Cost Card | Checklist | Client Menu."""
import copy
import tkinter as tk
from tkinter import ttk

from . import catering, rules, units
from .ui_common import (BG, CHARCOAL, LOW_FG, STEEL, StripedTreeview, confirm, modal,
                        parse_number, searchable_combo, set_heading)

# What the name prompts answer while ui_common.HEADLESS_DIALOGS is on (tests and screenshots).
ASK_ANSWERS = []

WHITE = "#FFFFFF"


def ask_text(parent, title, prompt, initial=""):
    from . import ui_common
    if ui_common.HEADLESS_DIALOGS:
        return ASK_ANSWERS.pop(0) if ASK_ANSWERS else (initial or None)
    from tkinter import simpledialog
    return simpledialog.askstring(title, prompt, initialvalue=initial, parent=parent)


def num_text(v):
    if v in (None, ""):
        return ""
    v = float(v)
    return str(int(v)) if v == int(v) else f"{v:.6f}".rstrip("0").rstrip(".")


def parse_box(text, what, allow_blank=True, minimum=None, maximum=None, whole=False):
    """A number typed in a Catering box. Blank is 0 (or None when allow_blank is 'none')."""
    t = (text or "").strip()
    for sign in ("$", "£", "€", "₩", "%", "±", "+/-"):
        t = t.replace(sign, "")
    t = t.strip()
    if not t:
        if allow_blank == "none":
            return None
        if allow_blank:
            return 0.0
        raise ValueError(f"{what} needs a number.")
    try:
        v = parse_number(t)
    except ValueError:
        raise ValueError(f"{what} must be a number. You typed '{text.strip()}'.") from None
    if minimum is not None and v < minimum:
        raise ValueError(f"{what} can't be below {num_text(minimum)}.")
    if maximum is not None and v > maximum:
        raise ValueError(f"{what} can't be above {num_text(maximum)}.")
    if whole and v != int(v):
        raise ValueError(f"{what} must be a whole number.")
    return v


class CateringScreen(tk.Frame):
    def __init__(self, parent, app, event_id=None):
        super().__init__(parent, bg=BG, padx=16, pady=10)
        self.app = app
        self.db = app.db
        self.cur = self.db.currency() or "$"
        self._loading = False
        self._save_job = None
        self.event_id = None
        self.ev = catering.new_event(self.cur)
        f = app.family
        from .ui import HomeScreen
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="Catering", font=(f, 18, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=(12, 8))
        for text, cmd in (("New Event", self.new_event), ("Open…", self.open_list),
                          ("Save as Template…", self.save_template),
                          ("Quote PDF…", self.quote_pdf)):
            b = ttk.Button(top, text=text, style="Small.TButton", command=cmd)
            b.pack(side="left", padx=(0, 5))
        # 0.3.18: one Go to menu, after the existing buttons (which stay as they are)
        self.goto_btn = ttk.Menubutton(top, text="Go to ▾", style="Small.TButton")
        self.goto_menu = tk.Menu(self.goto_btn, tearoff=0, font=(f, 11))
        for label, key in (("Recipe Manager", "recipes"), ("Cost Cards", "cost"),
                           ("Inventory", "inventory")):
            self.goto_menu.add_command(label=label, command=lambda k=key: self.go_to(k))
        self.goto_btn["menu"] = self.goto_menu
        self.goto_btn.pack(side="left", padx=(0, 5))
        self.title_lab = tk.Label(top, text="", font=(f, 11, "bold"), fg=STEEL, bg=BG,
                                  anchor="e")
        self.title_lab.pack(side="right", fill="x", expand=True)
        self._title_full = ""
        self._fit_card_jobs = set()
        self.title_lab.bind("<Configure>", lambda _e: self.fit_title(), add="+")

        self.status = tk.Label(self, text="All changes save as you make them.", bg=BG,
                               fg=STEEL, font=(f, 10), anchor="w")
        self.status.pack(fill="x", side="bottom")
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, pady=(8, 4))
        self.event_tab = tk.Frame(self.nb, bg=BG)
        self.card_tab = tk.Frame(self.nb, bg=BG)
        self.check_tab = tk.Frame(self.nb, bg=BG)
        self.client_menu_tab = tk.Frame(self.nb, bg=BG)
        self.nb.add(self.event_tab, text="Event")
        self.nb.add(self.card_tab, text="Cost Card")
        self.nb.add(self.check_tab, text="Checklist")
        self.nb.add(self.client_menu_tab, text="Client Menu")
        self.build_event_tab()
        self.build_card_tab()
        self.build_checklist_tab()
        self.build_client_menu_tab()
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        # 0.3.30: on a short window (Windows 125% scaling) the Balance due line was cut
        # off at the bottom of the Cost Card tab. The menu list above then shows fewer
        # rows (it still scrolls) so the totals box fits. Tall windows keep 8 rows.
        self.card_tab.bind("<Configure>", lambda _e: self.fit_card_tab(), add="+")
        self.tot["balance"].master.bind("<Configure>", lambda _e: self.fit_card_tab(), add="+")
        # The totals box can be drawn after the tab's own first tries ran out (for example
        # after visiting a Cost Card first), so fit again when the box itself shows.
        self.tot["balance"].master.bind("<Map>", lambda _e: self.queue_fit_card_tab(idle=True), add="+")
        self.card_tab.bind("<Map>", lambda _e: self.queue_fit_card_tab(idle=True), add="+")
        if event_id is None:
            events = self.db.list_events(templates=False)
            event_id = events[0]["id"] if events else None
        if event_id is not None:
            self.load_event(event_id)
        else:
            self.load_data(catering.new_event(self.cur), None)
        self.load_checklists()
        self.load_client_menus()

    # ---- saving ----------------------------------------------------------------------
    def say(self, text, bad=False):
        self.status.config(text=text, fg=LOW_FG if bad else STEEL)

    def changed(self):
        if self._loading:
            return
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except tk.TclError:
                pass
        self._save_job = self.after(400, self.save_now)

    def save_now(self):
        self._save_job = None
        self.event_id = self.db.save_event(self.ev, self.event_id)
        self.show_title()
        return self.event_id

    def flush(self):
        if self._save_job is not None:
            try:
                self.after_cancel(self._save_job)
            except tk.TclError:
                pass
            self.save_now()

    def go_to(self, key):
        """0.3.18: jump to Recipe Manager, Cost Cards or Inventory. Any change still
        waiting for its autosave (or typed in a notes box) is saved first."""
        from .ui_common import go_hop
        for k in list(self.event_texts):
            self.text_field(k)
        self.flush()
        go_hop(self.app, key)

    def destroy(self):
        try:
            self.flush()
        except Exception:
            pass
        for job in list(getattr(self, "_fit_card_jobs", ())):
            try:
                self.after_cancel(job)
            except Exception:
                pass
        super().destroy()

    def fit_title(self):
        """0.3.30: on a narrow window the event name at the top right lost its start
        (anchor east). Use the free space, and if it still does not fit, shorten the end
        with an ellipsis so the start of the name stays readable."""
        import tkinter.font as tkfont
        lab = self.title_lab
        full = getattr(self, "_title_full", "")
        avail = lab.winfo_width()
        if avail <= 1 or not full:
            return
        if not hasattr(self, "_title_font"):
            self._title_font = tkfont.Font(root=lab, font=lab.cget("font"))
        font = self._title_font
        shown = full
        if font.measure(full) > avail - 2:
            shown = "…"
            for n in range(len(full), 0, -1):
                cand = full[:n].rstrip() + "…"
                if font.measure(cand) <= avail - 2:
                    shown = cand
                    break
        if str(lab.cget("text")) != shown:
            lab.config(text=shown)

    def show_title(self):
        name = (self.ev.get("event_name") or "").strip() or "New event"
        self._title_full = name if self.event_id else name + " (not saved yet)"
        self.title_lab.config(text=self._title_full)
        self.fit_title()

    def load_event(self, event_id):
        row = self.db.get_event(event_id)
        if not row:
            return
        if row["is_template"]:
            self.load_data(catering.from_template(row["data"]), None)
            self.say(f"New event from the template '{row['name']}'. It saves as a new event "
                     "when you change something.")
        else:
            self.load_data(row["data"], event_id)

    def load_data(self, data, event_id):
        self.flush()
        ev = catering.new_event(self.cur)
        ev.update(copy.deepcopy(data or {}))
        self.ev = ev
        self.event_id = event_id
        self._loading = True
        try:
            for key, var in self.event_vars.items():
                v = ev.get(key)
                if key in ("deposit", "over_under_pct"):
                    var.set(num_text(v) if v else "")
                else:
                    var.set(v or "")
            for key, txt in self.event_texts.items():
                txt.delete("1.0", "end")
                txt.insert("1.0", ev.get(key) or "")
            for key, var in self.top_vars.items():
                var.set(num_text(ev.get(key)))
            self.tax_var.set(num_text(ev.get("tax_pct")))
            self.show_each.set(bool(ev.get("show_item_prices")))
        finally:
            self._loading = False
        self.show_title()
        self.refresh_card()

    def new_event(self):
        self.load_data(catering.new_event(self.cur), None)
        self.nb.select(self.event_tab)
        self.say("New event. It saves as soon as you type something.")

    def open_list(self):
        self.flush()
        EventListDialog(self)

    def save_template(self, name=None):
        self.flush()
        default = (self.ev.get("event_name") or "").strip() or "Template"
        name = name or ask_text(self, "Save as Template", "Template name:", default)
        if not name or not name.strip():
            return None
        data = copy.deepcopy(self.ev)
        data["event_name"] = name.strip()
        tid = self.db.save_event(data, None, is_template=True)
        self.say(f"Saved the template '{name.strip()}'. Open… lists it; opening it starts a "
                 "new event with the same menu and charges.")
        return tid

    def quote_pdf(self, path=None):
        from pathlib import Path
        from tkinter import filedialog, messagebox
        from . import pdf
        self.flush()
        if path is None:
            downloads = Path.home() / "Downloads"
            name = (self.ev.get("event_name") or "Catering").strip() or "Catering"
            path = filedialog.asksaveasfilename(
                parent=self, title="Save the Quote", defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=f"{name} Quote.pdf")
        if not path:
            return None
        try:
            pdf.quote_pdf(self.db, self.ev, path)
        except OSError as e:
            messagebox.showerror("Quote PDF", "Could not save the PDF there "
                                 f"({e.strerror or 'the file cannot be written'}). "
                                 "Pick another folder.", parent=self)
            return None
        self.say(f"Quote saved: {path}")
        return path

    # ---- Event tab -------------------------------------------------------------------
    def build_event_tab(self):
        f = self.app.family
        card = tk.Frame(self.event_tab, bg=WHITE, padx=16, pady=12, highlightthickness=1,
                        highlightbackground="#D5D9DD")
        card.pack(fill="both", expand=True, pady=(6, 0))
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)
        self.event_vars, self.event_texts, self.event_entries = {}, {}, {}

        def lab(r, c, text):
            tk.Label(card, text=text, bg=WHITE, fg=CHARCOAL, font=(f, 10, "bold"),
                     anchor="w").grid(row=r, column=c, sticky="nw", padx=(0, 8), pady=4)

        def entry(r, c, key, text, width=30, number=False, money=False, hint=None):
            lab(r, c, text)
            var = tk.StringVar()
            e = ttk.Entry(card, textvariable=var, width=width)
            if money or hint:
                # 0.3.18: a currency sign in front of the box, and/or a gray hint under it
                fr = tk.Frame(card, bg=WHITE)
                fr.grid(row=r, column=c + 1, sticky="w", pady=4, padx=(0, 18))
                if money:
                    tk.Label(fr, text=self.cur, bg=WHITE, fg=CHARCOAL,
                             font=(f, 10)).pack(side="left", padx=(0, 3))
                e = ttk.Entry(fr, textvariable=var, width=width)
                if hint:
                    e.pack(anchor="w")
                    tk.Label(fr, text=hint, bg=WHITE, fg=STEEL, font=(f, 9),
                             anchor="w").pack(anchor="w")
                else:
                    e.pack(side="left")
            else:
                e.grid(row=r, column=c + 1, sticky="w", pady=4, padx=(0, 18))
            self.event_vars[key] = var
            self.event_entries[key] = e
            var.trace_add("write", lambda *_a, k=key, n=number: self.event_field(k, n))
            return e

        entry(0, 0, "customer", "Customer")
        entry(1, 0, "event_name", "Event name")
        entry(2, 0, "date", "Date")
        entry(3, 0, "address", "Address")
        entry(4, 0, "final_count_due", "Final count due",
              hint="Last day to give the final guest count.")
        lab(5, 0, "Service style")
        var = tk.StringVar()
        cb = ttk.Combobox(card, textvariable=var, values=("",) + catering.SERVICE_STYLES,
                          width=14, state="readonly")
        cb.grid(row=5, column=1, sticky="w", pady=4)
        self.event_vars["service_style"] = var
        self.event_entries["service_style"] = cb
        var.trace_add("write", lambda *_a: self.event_field("service_style"))
        entry(6, 0, "client_budget", "Client budget", width=27, money=True)
        tk.Label(card, text="Their budget: per person or overall, a range or a not-to-exceed. "
                 "For you only; it never prints.", bg=WHITE, fg=STEEL, font=(f, 9),
                 wraplength=330, justify="left").grid(row=7, column=1, sticky="w")
        entry(8, 0, "deposit", "Deposit paid", width=12, number=True, money=True)

        entry(0, 2, "bar_times", "Bar times", width=26)
        lab(1, 2, "Dietary notes")
        t = tk.Text(card, height=3, width=34, wrap="word", font=(f, 10), relief="solid", bd=1)
        t.grid(row=1, column=3, rowspan=2, sticky="nw", pady=4)
        self.event_texts["dietary"] = t
        entry(3, 2, "over_under_pct", "Over/under ±%", width=8, number=True)
        tk.Label(card, text="Prints on the quote, e.g. 5 = the bill may move ±5% for small "
                 "changes without a new approval.", bg=WHITE, fg=STEEL, font=(f, 9),
                 wraplength=300, justify="left").grid(row=4, column=3, sticky="w")
        lab(5, 2, "Client provides /\nNotes")
        t2 = tk.Text(card, height=5, width=34, wrap="word", font=(f, 10), relief="solid", bd=1)
        t2.grid(row=5, column=3, rowspan=3, sticky="nw", pady=4)
        self.event_texts["client_provides"] = t2
        tk.Label(card, text="Prints in a box on the quote (e.g. client brings centerpieces). "
                 "A reminder, not contract wording.", bg=WHITE, fg=STEEL, font=(f, 9),
                 wraplength=300, justify="left").grid(row=8, column=3, sticky="nw")
        for key, txt in self.event_texts.items():
            txt.bind("<KeyRelease>", lambda _e, k=key: self.text_field(k), add="+")
            txt.bind("<FocusOut>", lambda _e, k=key: self.text_field(k), add="+")
        tk.Label(card, text="Headcount, Q%, food cost % and the menu are on the Cost Card tab.",
                 bg=WHITE, fg=STEEL, font=(f, 9, "italic")).grid(
            row=9, column=0, columnspan=4, sticky="w", pady=(10, 0))

    def event_field(self, key, number=False):
        if self._loading:
            return
        raw = self.event_vars[key].get()
        if number:
            names = {"deposit": "Deposit paid", "over_under_pct": "Over/under %"}
            try:
                v = parse_box(raw, names[key], allow_blank="none" if key == "over_under_pct"
                              else True, minimum=0)
            except ValueError as e:
                self.say(str(e), bad=True)
                return
            self.ev[key] = v
            self.say("All changes save as you make them.")
        else:
            self.ev[key] = raw.strip() if key != "address" else raw
        if key == "event_name":
            self.show_title()
        self.changed()
        if key == "deposit":
            self.refresh_totals()

    def text_field(self, key):
        if self._loading:
            return
        v = self.event_texts[key].get("1.0", "end-1c")
        if v != (self.ev.get(key) or ""):
            self.ev[key] = v
            self.changed()

    def set_event_fields(self, **fields):
        """Fill Event tab boxes (tests and screenshots)."""
        for k, v in fields.items():
            if k in self.event_texts:
                self.event_texts[k].delete("1.0", "end")
                self.event_texts[k].insert("1.0", v)
                self.text_field(k)
            else:
                self.event_vars[k].set(v)

    # ---- Cost Card tab ---------------------------------------------------------------
    TOP_FIELDS = (("headcount", "Headcount", 6), ("q_pct", "Q-factor %", 6),
                  ("fc_pct", "Food cost %", 6), ("buffer_pct", "Prep buffer %", 6),
                  ("step", "Round up to", 8))
    LINE_COLS = [("n", "#", 28, "e"), ("item", "Item", 140, "w"), ("type", "Type", 76, "w"),
                 ("per", "Per", 82, "w"), ("qty", "Qty", 38, "e"),
                 ("cost", "Cost each", 108, "e"), ("bill", "Billing", 76, "w"),
                 ("price", "Price", 112, "e"), ("make", "Prep: make", 196, "w")]
    CHARGE_COLS = [("name", "Charge", 140, "w"), ("how", "How", 104, "w"),
                   ("amount", "Amount", 76, "e"), ("markup", "Markup", 58, "e"),
                   ("total", "Total", 80, "e")]

    def build_card_tab(self):
        f = self.app.family
        bar = tk.Frame(self.card_tab, bg=BG)
        bar.pack(fill="x", pady=(6, 4))
        self.top_vars, self.top_entries = {}, {}
        for key, text, w in self.TOP_FIELDS:
            tk.Label(bar, text=text, bg=BG, fg=CHARCOAL, font=(f, 10, "bold")).pack(
                side="left", padx=(0, 4))
            if key == "step":
                tk.Label(bar, text=self.cur, bg=BG, fg=CHARCOAL, font=(f, 10)).pack(side="left")
            var = tk.StringVar()
            e = ttk.Entry(bar, textvariable=var, width=w, justify="right")
            e.pack(side="left", padx=(0, 12))
            self.top_vars[key] = var
            self.top_entries[key] = e
            var.trace_add("write", lambda *_a, k=key: self.top_field(k))

        mid = tk.Frame(self.card_tab, bg=BG)
        mid.pack(fill="x")
        self.lines = StripedTreeview(mid, columns=[c[0] for c in self.LINE_COLS],
                                     show="headings", selectmode="browse", height=8)
        for key, title, width, anchor in self.LINE_COLS:
            set_heading(self.lines, key, title, width, anchor, stretch=(key == "item"), pad=14)
        self.lines.tag_configure("problem", foreground=LOW_FG)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.lines.yview)
        self.lines.configure(yscrollcommand=sb.set)
        self.lines.pack(side="left", fill="x", expand=True, anchor="n")
        sb.pack(side="left", fill="y")
        self.lines.bind("<Double-1>", lambda e: self.edit_line())

        btns = tk.Frame(self.card_tab, bg=BG)
        btns.pack(fill="x", pady=(4, 4))
        for text, cmd in (("Add Line…", self.add_line), ("Insert Above…", self.insert_line),
                          ("Edit…", self.edit_line), ("Remove", self.remove_line),
                          ("Up", lambda: self.move_line(-1)), ("Down", lambda: self.move_line(1))):
            ttk.Button(btns, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))
        self.show_each = tk.BooleanVar(value=False)
        ttk.Checkbutton(btns, text="Show Per-Item Prices on the Quote", variable=self.show_each,
                        command=self.toggle_each).pack(side="right")
        self.problem_lab = tk.Label(self.card_tab, text="", bg=BG, fg=LOW_FG, font=(f, 9),
                                    anchor="w", justify="left", wraplength=960)
        self.problem_lab.pack(fill="x")

        low = tk.Frame(self.card_tab, bg=BG)
        low.pack(fill="both", expand=True, pady=(2, 0))
        box = tk.Frame(low, bg=WHITE, padx=12, pady=6, highlightthickness=1,
                       highlightbackground="#D5D9DD")
        box.pack(side="right", fill="y", padx=(10, 0), anchor="n")
        left = tk.Frame(low, bg=BG)
        left.pack(side="left", fill="both", expand=True)
        tk.Label(left, text="Charges", bg=BG, fg=CHARCOAL, font=(f, 12, "bold")).pack(anchor="w")
        cwrap = tk.Frame(left, bg=BG)
        cwrap.pack(fill="x")
        self.charges = StripedTreeview(cwrap, columns=[c[0] for c in self.CHARGE_COLS],
                                       show="headings", selectmode="browse", height=4)
        for key, title, width, anchor in self.CHARGE_COLS:
            set_heading(self.charges, key, title, width, anchor, stretch=(key == "name"), pad=14)
        self.charges.pack(side="left", fill="x", expand=True)
        self.charges.bind("<Double-1>", lambda e: self.edit_charge())
        cb = tk.Frame(left, bg=BG)
        cb.pack(fill="x", pady=(4, 0))
        for text, cmd in (("Add Charge…", self.add_charge), ("Edit…", self.edit_charge),
                          ("Remove", self.remove_charge)):
            ttk.Button(cb, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))
        self.math_lab = tk.Label(left, text="", bg=BG, fg=STEEL, font=(f, 9), anchor="w",
                                 justify="left", wraplength=540)
        self.math_lab.pack(fill="x", pady=(4, 0))
        self.tot = {}
        rows = (("cost_pp", "Cost per person (before Q)"), ("price_pp", "Price per person"),
                ("food_total", "× guests"), ("charges", "Charges"), ("subtotal", "Subtotal"),
                ("tax", "Tax %"), ("total", "Total"), ("deposit", "Deposit paid"),
                ("balance", "Balance due"))
        for r, (key, text) in enumerate(rows):
            bold = key in ("price_pp", "subtotal", "total", "balance")
            lab = tk.Label(box, text=text, bg=WHITE, fg=CHARCOAL,
                           font=(f, 10, "bold" if bold else "normal"), anchor="w")
            lab.grid(row=r, column=0, sticky="w")
            if key == "tax":
                self.tax_var = tk.StringVar()
                te = ttk.Entry(box, textvariable=self.tax_var, width=5, justify="right")
                te.grid(row=r, column=1, sticky="w", padx=(6, 0))
                self.tax_entry = te
                self.tax_var.trace_add("write", lambda *_a: self.top_field("tax_pct"))
            val = tk.Label(box, text="", bg=WHITE, fg=CHARCOAL,
                           font=(f, 10, "bold" if bold else "normal"), anchor="e")
            val.grid(row=r, column=2, sticky="e", padx=(10, 0))
            self.tot[key] = val
            if key == "food_total":
                self.guests_lab = lab
            if key == "price_pp":
                self.mult_lab = tk.Label(box, text="", bg=WHITE, fg=STEEL, font=(f, 9))
                self.mult_lab.grid(row=r, column=1, sticky="w", padx=(6, 0))

    def queue_fit_card_tab(self, idle=False, delay=None):
        """Schedule fit_card_tab, remembering the job so destroy() can cancel it
        (a job left over after the screen closed printed 'invalid command name')."""
        def run():
            self._fit_card_jobs.discard(job[0])
            if self.winfo_exists():
                self.fit_card_tab()
        job = [None]
        try:
            if delay is not None:
                job[0] = self.after(delay, run)
            else:
                job[0] = self.after_idle(run)
        except tk.TclError:
            return
        self._fit_card_jobs.add(job[0])

    def fit_card_tab(self):
        box = self.tot["balance"].master
        if not self.winfo_exists() or not box.winfo_exists():
            return
        if not box.winfo_ismapped():
            # The tab may not be drawn yet; try again shortly, a few times.
            tries = getattr(self, "_fit_card_tries", 0)
            if tries < 10:
                self._fit_card_tries = tries + 1
                self.queue_fit_card_tab(delay=30)
            return
        self._fit_card_tries = 0
        if getattr(self, "_fitting_card", False):
            return
        self._fitting_card = True
        try:
            lines = self.lines
            if int(lines.cget("height")) != 8:
                lines.configure(height=8)
                self.update_idletasks()
            h = 8
            while h > 3 and box.winfo_height() < box.winfo_reqheight() - 1:
                h -= 1
                lines.configure(height=h)
                self.update_idletasks()
        finally:
            self._fitting_card = False

    def top_field(self, key):
        if self._loading:
            return
        var = self.tax_var if key == "tax_pct" else self.top_vars[key]
        names = {"headcount": "Headcount", "q_pct": "Q-factor %", "fc_pct": "Food cost %",
                 "buffer_pct": "Prep buffer %", "step": "Round up to", "tax_pct": "Tax %"}
        try:
            v = parse_box(var.get(), names[key], minimum=0, whole=(key == "headcount"),
                          maximum=100 if key == "fc_pct" else None)
            if key == "fc_pct" and v <= 0:
                raise ValueError("Food cost % has to be above 0 (for example 32).")
        except ValueError as e:
            self.say(str(e), bad=True)
            return
        self.ev[key] = int(v) if key == "headcount" else v
        self.say("All changes save as you make them.")
        self.changed()
        self.refresh_card()

    def set_top(self, **fields):
        """Type into the Cost Card top bar (tests and screenshots)."""
        for k, v in fields.items():
            (self.tax_var if k == "tax_pct" else self.top_vars[k]).set(str(v))

    def toggle_each(self):
        self.ev["show_item_prices"] = bool(self.show_each.get())
        self.changed()

    def money(self, v):
        return rules.format_money(v, self.cur) if v is not None else "—"

    def cost4(self, v):
        if v is None:
            return "—"
        if self.cur in rules.WHOLE_CURRENCIES:
            return f"{self.cur}{v:,.2f}"
        return f"{self.cur}{v:,.4f}"

    def refresh_card(self):
        if not hasattr(self, "lines"):
            return
        calc = catering.compute(self.db, self.ev)
        self.calc = calc
        sel = self.lines.selection()
        self.lines.delete(*self.lines.get_children())
        for row in calc["rows"]:
            per = catering.MODE_LABELS[row["mode"]]
            if row["billing"] == "separate":
                if row["waived"]:
                    price = "Complimentary"
                elif row["price"] is None:
                    price = "—"
                else:
                    tag = "" if row["line"].get("price") not in (None, "") else " (suggested)"
                    price = self.money(row["price"]) + tag.replace("suggested", "sugg.")
            else:
                price = "in price"
            if row["type"] == "recipe" and row["batches"] is not None:
                make = (f"{row['make']} portions · {row['batches']:.2f} batch"
                        f"{'' if abs(row['batches'] - 1) < 1e-9 else 'es'}")
            else:
                make = f"{row['make']} {row['unit'] or ''}".strip()
            cost = self.cost4(row["cost"])
            if row["unit"] and row["cost"] is not None and row["type"] == "item":
                cost += f" / {row['unit']}"
            self.lines.insert("", "end", iid=str(row["index"]), values=(
                row["index"] + 1, row["name"] or "(no name)",
                catering.TYPE_LABELS.get(row["type"], ""), per, units.fmt(row["qty"]),
                cost, "Included" if row["billing"] == "included" else "Separate", price, make),
                tags=("problem",) if row["error"] else ())
        for s in sel:
            if self.lines.exists(s):
                self.lines.selection_set(s)
        self.problem_lab.config(text="  ".join("⚠ " + p for p in calc["problems"]))
        csel = self.charges.selection()
        self.charges.delete(*self.charges.get_children())
        for i, c in enumerate(calc["charge_rows"]):
            ch = c["charge"]
            amt = float(ch.get("amount") or 0)
            self.charges.insert("", "end", iid=str(i), values=(
                c["name"], catering.CHARGE_MODES.get(ch.get("mode"), ""),
                f"{units.fmt(amt)}%" if ch.get("mode") == "pct" else self.money(amt),
                f"+{units.fmt(float(ch.get('markup_pct') or 0))}%"
                if ch.get("markup_pct") else "", self.money(c["total"])))
        for s in csel:
            if self.charges.exists(s):
                self.charges.selection_set(s)
        self.refresh_totals()
        self.queue_fit_card_tab(idle=True)

    def refresh_totals(self):
        calc = catering.compute(self.db, self.ev)
        self.calc = calc
        t = self.tot
        t["cost_pp"].config(text=self.cost4(calc["cost_pp"]))
        t["price_pp"].config(text=self.money(calc["price_pp"]))
        self.mult_lab.config(text=f"{calc['multiplier']:.2f}× cost" if calc["multiplier"]
                             else "")
        self.guests_lab.config(text=f"× {calc['headcount']} guests")
        t["food_total"].config(text=self.money(calc["food_total"]))
        t["charges"].config(text=self.money(calc["charges"]))
        t["subtotal"].config(text=self.money(calc["subtotal"]))
        t["tax"].config(text=self.money(calc["tax"]))
        t["total"].config(text=self.money(calc["total"]))
        t["deposit"].config(text=("-" + self.money(calc["deposit"])) if calc["deposit"]
                            else self.money(0))
        t["balance"].config(text=self.money(calc["balance"]))
        if calc["cost_pp"]:
            self.math_lab.config(text=(
                f"Math: {calc['cost_pp']:.4f} × {1 + calc['q_pct'] / 100:.2f} (Q "
                f"{units.fmt(calc['q_pct'])}%) = {calc['after_q']:.4f} ÷ "
                f"{units.fmt(calc['fc_pct'])}% = {calc['raw_price']:.4f} → rounded up to "
                f"{self.money(calc['price_pp'])}. The prep buffer "
                f"({units.fmt(calc['buffer_pct'])}%) changes Prep: make only, never the bill."))
        else:
            self.math_lab.config(text="Add lines to see the price per person.")

    # ---- cost card lines ---------------------------------------------------------------
    def selected_line(self):
        sel = self.lines.selection()
        return int(sel[0]) if sel else None

    def add_line(self):
        LineDialog(self, None)

    def insert_line(self):
        LineDialog(self, None, above=self.selected_line())

    def edit_line(self):
        i = self.selected_line()
        if i is not None:
            LineDialog(self, i)

    def put_line(self, line, index=None, above=None):
        """Save a line from the dialog (or a test): replace index, insert above, or append."""
        lines = self.ev.setdefault("lines", [])
        if index is not None:
            lines[index] = line
            pos = index
        elif above is not None:
            lines.insert(above, line)
            pos = above
        else:
            lines.append(line)
            pos = len(lines) - 1
        self.changed()
        self.refresh_card()
        self.lines.selection_set(str(pos))
        return pos

    def remove_line(self):
        i = self.selected_line()
        if i is None:
            return
        name = self.calc["rows"][i]["name"] if i < len(self.calc["rows"]) else "this line"
        if not confirm(self, "Remove Line", f"Remove {name} from this event?"):
            return
        del self.ev["lines"][i]
        self.changed()
        self.refresh_card()

    def move_line(self, delta):
        i = self.selected_line()
        lines = self.ev.get("lines") or []
        if i is None or not 0 <= i + delta < len(lines):
            return
        lines[i], lines[i + delta] = lines[i + delta], lines[i]
        self.changed()
        self.refresh_card()
        self.lines.selection_set(str(i + delta))

    # ---- charges -----------------------------------------------------------------------
    def selected_charge(self):
        sel = self.charges.selection()
        return int(sel[0]) if sel else None

    def add_charge(self):
        ChargeDialog(self, None)

    def edit_charge(self):
        i = self.selected_charge()
        if i is not None:
            ChargeDialog(self, i)

    def put_charge(self, charge, index=None):
        ch = self.ev.setdefault("charges", [])
        if index is None:
            ch.append(charge)
            index = len(ch) - 1
        else:
            ch[index] = charge
        self.changed()
        self.refresh_card()
        self.charges.selection_set(str(index))
        return index

    def remove_charge(self):
        i = self.selected_charge()
        if i is None:
            return
        name = self.ev["charges"][i].get("name") or "this charge"
        if not confirm(self, "Remove Charge", f"Remove {name} from this event?"):
            return
        del self.ev["charges"][i]
        self.changed()
        self.refresh_card()

    # ---- Checklist tab -----------------------------------------------------------------
    def build_checklist_tab(self):
        f = self.app.family
        bar = tk.Frame(self.check_tab, bg=BG)
        bar.pack(fill="x", pady=(6, 4))
        tk.Label(bar, text="Checklist", bg=BG, fg=CHARCOAL, font=(f, 10, "bold")).pack(
            side="left", padx=(0, 6))
        self.check_var = tk.StringVar()
        self.check_cb = ttk.Combobox(bar, textvariable=self.check_var, width=24,
                                     state="readonly")
        self.check_cb.pack(side="left", padx=(0, 8))
        self.check_cb.bind("<<ComboboxSelected>>", lambda e: self.pick_checklist())
        for text, cmd in (("New List…", self.new_checklist), ("Rename…", self.rename_checklist),
                          ("Delete List", self.delete_checklist)):
            ttk.Button(bar, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))
        ttk.Button(bar, text="Print / PDF…", command=self.print_checklist).pack(side="right")
        mid = tk.Frame(self.check_tab, bg=BG)
        mid.pack(fill="both", expand=True)
        self.check_tree = StripedTreeview(mid, columns=("n", "item", "qty"), show="headings",
                                          selectmode="browse")
        set_heading(self.check_tree, "n", "#", 34, "e", pad=14)
        set_heading(self.check_tree, "item", "Item", 420, "w", stretch=True, pad=14)
        set_heading(self.check_tree, "qty", "Qty", 80, "e", pad=14)
        self.check_tree.tag_configure("section", font=(f, 11, "bold"), foreground=CHARCOAL)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.check_tree.yview)
        self.check_tree.configure(yscrollcommand=sb.set)
        self.check_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.check_tree.bind("<Double-1>", lambda e: self.edit_row())
        btns = tk.Frame(self.check_tab, bg=BG)
        btns.pack(fill="x", pady=(4, 2))
        for text, cmd in (("Add…", self.add_row), ("Insert Above…", self.insert_row),
                          ("Edit…", self.edit_row), ("Remove", self.remove_row),
                          ("Up", lambda: self.move_row(-1)), ("Down", lambda: self.move_row(1))):
            ttk.Button(btns, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))
        tk.Label(self.check_tab, text="Section headings (Food, Dining Ware …) are your own. The "
                 "printout has Packed, Loaded and Returned boxes to tick on paper, Packed by and "
                 "Checked by lines, and a Notes space. It prints this event's customer, event, "
                 "date and address.", bg=BG, fg=STEEL, font=(f, 9), wraplength=960,
                 justify="left", anchor="w").pack(fill="x")
        self.checklist_id = None

    def load_checklists(self, select_id=None):
        lists = self.db.list_checklists()
        self._lists = lists
        self.check_cb.configure(values=[c["name"] for c in lists])
        if select_id is None:
            select_id = self.checklist_id
        ids = [c["id"] for c in lists]
        if select_id not in ids:
            select_id = ids[0] if ids else None
        self.checklist_id = select_id
        cl = self.db.get_checklist(select_id) if select_id else None
        self.check_var.set(cl["name"] if cl else "")
        self.refresh_rows()

    def pick_checklist(self):
        i = self.check_cb.current()
        if 0 <= i < len(self._lists):
            self.checklist_id = self._lists[i]["id"]
            self.refresh_rows()

    def rows(self):
        cl = self.db.get_checklist(self.checklist_id) if self.checklist_id else None
        return cl["rows"] if cl else []

    def refresh_rows(self):
        t = self.check_tree
        sel = t.selection()
        t.delete(*t.get_children())
        n = 0
        for i, r in enumerate(self.rows()):
            if r.get("kind") == "section":
                t.insert("", "end", iid=str(i), values=("", (r.get("name") or "").upper(), ""),
                         tags=("section",))
            else:
                n += 1
                q = r.get("qty")
                t.insert("", "end", iid=str(i), values=(
                    n, r.get("name") or "", "" if q in (None, "") else units.fmt(float(q))))
        for s in sel:
            if t.exists(s):
                t.selection_set(s)

    def new_checklist(self, name=None):
        name = name or ask_text(self, "New Checklist", "Name (e.g. Drop-off, Full Service, Bar):")
        if not name or not name.strip():
            return None
        cid = self.db.add_checklist(name)
        self.load_checklists(cid)
        return cid

    def rename_checklist(self, name=None):
        if not self.checklist_id:
            return
        cl = self.db.get_checklist(self.checklist_id)
        name = name or ask_text(self, "Rename Checklist", "New name:", cl["name"])
        if name and name.strip():
            self.db.update_checklist(self.checklist_id, name=name)
            self.load_checklists(self.checklist_id)

    def delete_checklist(self):
        if not self.checklist_id:
            return
        cl = self.db.get_checklist(self.checklist_id)
        if confirm(self, "Delete Checklist", f"Delete the checklist '{cl['name']}'?"):
            self.db.delete_checklist(self.checklist_id)
            self.checklist_id = None
            self.load_checklists()

    def selected_row(self):
        sel = self.check_tree.selection()
        return int(sel[0]) if sel else None

    def put_row(self, row, index=None, above=None):
        if not self.checklist_id:
            self.new_checklist("Checklist")
        rows = self.rows()
        if index is not None:
            rows[index] = row
            pos = index
        elif above is not None:
            rows.insert(above, row)
            pos = above
        else:
            rows.append(row)
            pos = len(rows) - 1
        self.db.update_checklist(self.checklist_id, rows=rows)
        self.refresh_rows()
        self.check_tree.selection_set(str(pos))
        return pos

    def add_row(self):
        RowDialog(self, None)

    def insert_row(self):
        RowDialog(self, None, above=self.selected_row())

    def edit_row(self):
        i = self.selected_row()
        if i is not None:
            RowDialog(self, i)

    def remove_row(self):
        i = self.selected_row()
        if i is None:
            return
        rows = self.rows()
        del rows[i]
        self.db.update_checklist(self.checklist_id, rows=rows)
        self.refresh_rows()

    def move_row(self, delta):
        i = self.selected_row()
        rows = self.rows()
        if i is None or not 0 <= i + delta < len(rows):
            return
        rows[i], rows[i + delta] = rows[i + delta], rows[i]
        self.db.update_checklist(self.checklist_id, rows=rows)
        self.refresh_rows()
        self.check_tree.selection_set(str(i + delta))

    def print_checklist(self, path=None):
        from pathlib import Path
        from tkinter import filedialog, messagebox
        from . import pdf
        if not self.checklist_id:
            self.say("Make a checklist first (New List…).", bad=True)
            return None
        cl = self.db.get_checklist(self.checklist_id)
        if path is None:
            downloads = Path.home() / "Downloads"
            path = filedialog.asksaveasfilename(
                parent=self, title="Save the Checklist", defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=f"{cl['name']} Checklist.pdf")
        if not path:
            return None
        try:
            pdf.checklist_pdf(self.db, cl, self.ev, path)
        except OSError as e:
            messagebox.showerror("Checklist", "Could not save the PDF there "
                                 f"({e.strerror or 'the file cannot be written'}). "
                                 "Pick another folder.", parent=self)
            return None
        self.say(f"Checklist saved: {path}")
        return path

    def _on_tab_changed(self, _event=None):
        try:
            current = self.nb.select()
        except tk.TclError:
            return
        if current == str(self.client_menu_tab):
            self.cm_refresh_templates()
            self.refresh_cm_rows()
        if current == str(self.card_tab):
            self.queue_fit_card_tab(idle=True)

    # ==================================================================================
    # 0.3.27: CLIENT MENU TAB (standing takeaway catering menu with per-serving macros)
    # ==================================================================================
    CM_COLS = (
        ("#", 30, "e", 0),
        ("Menu / Dish (As Printed)", 240, "w", 1),
        ("Calories", 54, "e", 0),
        ("Protein g", 58, "e", 0),
        ("Fat g", 46, "e", 0),
        ("Carbs g", 52, "e", 0),
        ("Sodium mg", 64, "e", 0),
        ("Price per Person", 92, "e", 0),
        ("Price From", 190, "w", 0),
    )
    CM_SEL_BG = "#4A6984"
    CM_STRIPE_BG = "#F3F5F7"
    CM_HEAD_BG = "#E4E7EB"

    def build_client_menu_tab(self):
        f = self.app.family
        self.cm_sheet_id = None
        self._cm_sheets = []
        self._cm_templates = []
        self.cm_selected = None
        self._cm_row_widgets = {}
        self._cm_desc_labels = []
        self._cm_wrap = 380
        self._cm_loading_price = False

        # Top sheet bar
        bar = tk.Frame(self.client_menu_tab, bg=BG)
        bar.pack(fill="x", pady=(6, 4))
        tk.Label(bar, text="Sheet", bg=BG, fg=CHARCOAL, font=(f, 10, "bold")).pack(
            side="left", padx=(0, 6))
        self.cm_var = tk.StringVar()
        self.cm_cb = ttk.Combobox(bar, textvariable=self.cm_var, width=22, state="readonly")
        self.cm_cb.pack(side="left", padx=(0, 8))
        self.cm_cb.bind("<<ComboboxSelected>>", lambda e: self.pick_client_menu())
        for text, cmd in (("New Sheet…", self.new_client_menu),
                          ("Rename…", self.rename_client_menu),
                          ("Delete Sheet", self.delete_client_menu)):
            ttk.Button(bar, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))
        ttk.Button(bar, text="Print / PDF…", command=self.print_client_menu).pack(side="right")

        # Scrollable wrapped-row table with pinned column headers
        tbl_wrap = tk.Frame(self.client_menu_tab, bg=WHITE, highlightthickness=1,
                            highlightbackground="#C6CACF")
        tbl_wrap.pack(fill="both", expand=True)

        self.cm_head = tk.Frame(tbl_wrap, bg=self.CM_HEAD_BG)
        self.cm_head.pack(fill="x")
        for c, (label, w, anchor, weight) in enumerate(self.CM_COLS):
            self.cm_head.grid_columnconfigure(c, minsize=w, weight=weight)
            tk.Label(self.cm_head, text=label, bg=self.CM_HEAD_BG, fg=CHARCOAL,
                     font=(f, 9, "bold"), anchor=anchor, padx=5, pady=4).grid(
                row=0, column=c, sticky="ew")
        # Right spacer for the scrollbar width so columns align with the body
        self.cm_head.grid_columnconfigure(len(self.CM_COLS), minsize=16, weight=0)

        body = tk.Frame(tbl_wrap, bg=WHITE)
        body.pack(fill="both", expand=True)
        self.cm_canvas = tk.Canvas(body, bg=WHITE, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.cm_canvas.yview)
        self.cm_canvas.configure(yscrollcommand=sb.set)
        self.cm_canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self.cm_inner = tk.Frame(self.cm_canvas, bg=WHITE)
        self._cm_win = self.cm_canvas.create_window((0, 0), window=self.cm_inner, anchor="nw")
        self.cm_inner.bind("<Configure>", self._cm_on_inner_configure)
        self.cm_canvas.bind("<Configure>", self._cm_on_canvas_configure)
        self._cm_bind_scroll(self.cm_canvas)
        self._cm_bind_scroll(self.cm_inner)

        # Action buttons row
        btns = tk.Frame(self.client_menu_tab, bg=BG)
        btns.pack(fill="x", pady=(4, 4))
        for text, cmd in (("Add Menu…", self.cm_add_menu),
                          ("Add Dish…", self.cm_add_dish),
                          ("Edit…", self.cm_edit_selected),
                          ("Remove", self.cm_remove_selected),
                          ("Up", lambda: self.cm_move_selected(-1)),
                          ("Down", lambda: self.cm_move_selected(1))):
            ttk.Button(btns, text=text, style="Small.TButton", command=cmd).pack(
                side="left", padx=(0, 4))

        # Bottom area: Price editor box (left) + plain-English notes (right)
        bottom = tk.Frame(self.client_menu_tab, bg=BG)
        bottom.pack(fill="x", pady=(0, 2))

        pbox = tk.Frame(bottom, bg=WHITE, highlightthickness=1, highlightbackground="#D0D4D8",
                        padx=10, pady=6)
        pbox.pack(side="left", anchor="n")
        self.cm_price_title = tk.Label(pbox, text="Price per person", bg=WHITE, fg=CHARCOAL,
                                       font=(f, 10, "bold"), anchor="w")
        self.cm_price_title.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 3))

        self.cm_price_mode = tk.StringVar(value="typed")
        self.cm_price_var = tk.StringVar()
        self.cm_tpl_var = tk.StringVar()

        r1 = tk.Frame(pbox, bg=WHITE)
        r1.grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 3))
        self.cm_rb_typed = ttk.Radiobutton(
            r1, text="Typed In", value="typed", variable=self.cm_price_mode,
            command=self._cm_price_mode_changed)
        self.cm_rb_typed.pack(side="left", padx=(0, 12))
        tk.Label(r1, text=self.cur, bg=WHITE, fg=CHARCOAL, font=(f, 10)).pack(
            side="left", padx=(0, 2))
        self.cm_price_entry = ttk.Entry(r1, textvariable=self.cm_price_var, width=9,
                                        justify="right")
        self.cm_price_entry.pack(side="left", padx=(0, 6))
        self.cm_price_entry.bind("<Return>", lambda e: self.cm_save_typed_price())
        self.cm_price_entry.bind("<FocusOut>", lambda e: self.cm_save_typed_price())
        tk.Label(r1, text="per person", bg=WHITE, fg=STEEL, font=(f, 9)).pack(side="left")

        r2 = tk.Frame(pbox, bg=WHITE)
        r2.grid(row=2, column=0, columnspan=4, sticky="w", pady=(0, 2))
        self.cm_rb_tpl = ttk.Radiobutton(
            r2, text="From Saved Catering Template", value="template",
            variable=self.cm_price_mode, command=self._cm_price_mode_changed)
        self.cm_rb_tpl.pack(side="left", padx=(0, 6))
        self.cm_tpl_cb = ttk.Combobox(r2, textvariable=self.cm_tpl_var, width=16,
                                      state="readonly")
        self.cm_tpl_cb.pack(side="left", padx=(0, 6))
        self.cm_tpl_cb.bind("<<ComboboxSelected>>", lambda e: self._cm_update_tpl_hint())
        self.cm_use_tpl_btn = ttk.Button(
            r2, text="Use Template Price", style="Small.TButton",
            command=self.cm_use_template_price)
        self.cm_use_tpl_btn.pack(side="left")

        self.cm_tpl_hint = tk.Label(pbox, text="", bg=WHITE, fg=STEEL, font=(f, 8), anchor="w")
        self.cm_tpl_hint.grid(row=3, column=0, columnspan=4, sticky="w")

        notes = tk.Frame(bottom, bg=BG)
        notes.pack(side="left", fill="both", expand=True, padx=(12, 0))
        note_labels = []
        for line in (
            "Print / PDF… prints the takeaway Catering Menu sheet for people shopping around.",
            "Macros come from each dish's recipe, per serving. They fill in on their own.",
            "* Incomplete: an ingredient is not linked to nutrition yet (prints blank on the client PDF).",
            "Edit… changes a menu name or dish wording on this sheet only; recipes stay unchanged.",
            "The Quote PDF stays the contract, with its cost breakdown and no macros.",
        ):
            nl = tk.Label(notes, text=line, bg=BG, fg=STEEL, font=(f, 8), anchor="w",
                          justify="left", wraplength=420)
            nl.pack(fill="x", anchor="w")
            note_labels.append(nl)
        notes.bind("<Configure>", lambda e: [
            lbl.configure(wraplength=max(200, e.width - 8)) for lbl in note_labels
        ])

    def _cm_bind_scroll(self, widget):
        widget.bind("<Button-4>", lambda e: self.cm_canvas.yview_scroll(-3, "units"), add="+")
        widget.bind("<Button-5>", lambda e: self.cm_canvas.yview_scroll(3, "units"), add="+")
        widget.bind("<MouseWheel>",
                    lambda e: self.cm_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
                    add="+")

    def _cm_on_inner_configure(self, _event=None):
        self.cm_canvas.configure(scrollregion=self.cm_canvas.bbox("all"))

    def _cm_on_canvas_configure(self, event):
        self.cm_canvas.itemconfigure(self._cm_win, width=event.width)
        fixed = sum(w for _, w, _, wt in self.CM_COLS if wt == 0)
        new_wrap = max(180, event.width - fixed - 24)
        if abs(new_wrap - self._cm_wrap) >= 4:
            self._cm_wrap = new_wrap
            for lbl in self._cm_desc_labels:
                try:
                    lbl.configure(wraplength=new_wrap)
                except tk.TclError:
                    pass

    def load_client_menus(self, select_id=None):
        sheets = self.db.list_client_menus()
        self._cm_sheets = sheets
        self.cm_cb.configure(values=[s["name"] for s in sheets])
        if select_id is None:
            select_id = self.cm_sheet_id
        ids = [s["id"] for s in sheets]
        if select_id not in ids:
            select_id = ids[0] if ids else None
        self.cm_sheet_id = select_id
        sh = self.db.get_client_menu(select_id) if select_id else None
        self.cm_var.set(sh["name"] if sh else "")
        self.cm_selected = None
        self.cm_refresh_templates()
        self.refresh_cm_rows()

    def pick_client_menu(self):
        i = self.cm_cb.current()
        if 0 <= i < len(self._cm_sheets):
            self.cm_sheet_id = self._cm_sheets[i]["id"]
            self.cm_selected = None
            self.refresh_cm_rows()

    def cm_data(self):
        sh = self.db.get_client_menu(self.cm_sheet_id) if self.cm_sheet_id else None
        if not sh:
            return catering.new_client_menu_data()
        return sh["data"]

    def _cm_save_data(self, data):
        if not self.cm_sheet_id:
            self.cm_sheet_id = self.db.add_client_menu("Catering Menu", data)
            self.load_client_menus(self.cm_sheet_id)
            return
        self.db.update_client_menu(self.cm_sheet_id, data=data)

    def new_client_menu(self, name=None):
        name = name or ask_text(self, "New Client Menu Sheet",
                                "Sheet name (e.g. Catering Menu, Holiday Menu):")
        if not name or not name.strip():
            return None
        sid = self.db.add_client_menu(name, catering.new_client_menu_data())
        self.load_client_menus(sid)
        return sid

    def rename_client_menu(self, name=None):
        if not self.cm_sheet_id:
            return
        sh = self.db.get_client_menu(self.cm_sheet_id)
        name = name or ask_text(self, "Rename Client Menu Sheet", "New name:", sh["name"])
        if name and name.strip():
            self.db.update_client_menu(self.cm_sheet_id, name=name)
            self.load_client_menus(self.cm_sheet_id)

    def delete_client_menu(self):
        if not self.cm_sheet_id:
            return
        sh = self.db.get_client_menu(self.cm_sheet_id)
        if confirm(self, "Delete Sheet", f"Delete the client menu sheet '{sh['name']}'?"):
            self.db.delete_client_menu(self.cm_sheet_id)
            self.cm_sheet_id = None
            self.load_client_menus()

    def cm_refresh_templates(self):
        tpls = self.db.list_events(templates=True)
        self._cm_templates = tpls
        names = [t["name"] for t in tpls]
        self.cm_tpl_cb.configure(values=names)
        if self.cm_tpl_var.get() not in names:
            self.cm_tpl_var.set(names[0] if names else "")
        self._cm_update_tpl_hint()

    def _cm_update_tpl_hint(self):
        idx = self.cm_tpl_cb.current()
        if 0 <= idx < len(self._cm_templates):
            tpl = self._cm_templates[idx]
            p = catering.template_price_pp(self.db, tpl["id"])
            if p is not None and p > 0:
                self.cm_tpl_hint.config(
                    text=f"{tpl['name']} price per person: {self.money(p)}")
            else:
                self.cm_tpl_hint.config(text=f"{tpl['name']}: no price per person yet")
        else:
            self.cm_tpl_hint.config(text="No saved catering templates yet.")

    def _cm_active_menu_index(self):
        menus = self.cm_data().get("menus") or []
        if not menus:
            return None
        if self.cm_selected and 0 <= self.cm_selected[1] < len(menus):
            return self.cm_selected[1]
        return 0

    def refresh_cm_rows(self):
        f = self.app.family
        for w in self.cm_inner.winfo_children():
            w.destroy()
        self._cm_row_widgets = {}
        self._cm_desc_labels = []
        data = self.cm_data()
        menus = data.get("menus") or []

        if self.cm_selected:
            kind = self.cm_selected[0]
            mi = self.cm_selected[1]
            if not (0 <= mi < len(menus)):
                self.cm_selected = None
            elif kind == "dish":
                di = self.cm_selected[2]
                if not (0 <= di < len(menus[mi].get("dishes") or [])):
                    self.cm_selected = ("menu", mi)
        if self.cm_selected is None and menus:
            self.cm_selected = ("menu", 0)

        if not menus:
            tk.Label(
                self.cm_inner,
                text="No menus on this sheet yet. Click Add Menu… to start.",
                bg=WHITE, fg=STEEL, font=(f, 10), padx=12, pady=16, anchor="w"
            ).pack(fill="x")
            self._cm_refresh_price_box()
            return

        dish_num = 0
        for mi, menu in enumerate(menus):
            # Menu heading row
            self._cm_make_row(
                ("menu", mi),
                base_bg=WHITE,
                cells=[
                    ("", (f, 9), "e"),
                    (menu.get("name") or f"Menu {mi + 1}", (f, 10, "bold"), "w"),
                    ("", (f, 8), "e"), ("", (f, 8), "e"), ("", (f, 8), "e"),
                    ("", (f, 8), "e"), ("", (f, 8), "e"), ("", (f, 9), "e"), ("", (f, 9), "w"),
                ],
                is_desc=False,
                pad_top=6 if mi > 0 else 4,
            )

            # Dish rows
            for di, dish in enumerate(menu.get("dishes") or []):
                dish_num += 1
                info = catering.client_menu_dish_nutrition(self.db, dish)
                ed = info["editor_cells"]
                bg = self.CM_STRIPE_BG if (di % 2 == 1) else WHITE
                self._cm_make_row(
                    ("dish", mi, di),
                    base_bg=bg,
                    cells=[
                        (str(dish_num), (f, 9), "e"),
                        (dish.get("text") or "", (f, 9), "w"),
                        (ed[0], (f, 8), "e"),
                        (ed[1], (f, 8), "e"),
                        (ed[2], (f, 8), "e"),
                        (ed[3], (f, 8), "e"),
                        (ed[4], (f, 8), "e"),
                        ("", (f, 9), "e"),
                        ("", (f, 9), "w"),
                    ],
                    is_desc=True,
                )

            # Price per person row
            price = menu.get("price")
            p_str = self.money(float(price)) if price not in (None, "") else ""
            if price in (None, ""):
                src_str = ""
            elif menu.get("price_source") == "template" and menu.get("template_name"):
                src_str = f"From template: {menu['template_name']}"
            else:
                src_str = "Typed in"
            self._cm_make_row(
                ("price", mi),
                base_bg=WHITE,
                cells=[
                    ("", (f, 9), "e"),
                    ("Price per person", (f, 9, "bold"), "w"),
                    ("", (f, 8), "e"), ("", (f, 8), "e"), ("", (f, 8), "e"),
                    ("", (f, 8), "e"), ("", (f, 8), "e"),
                    (p_str, (f, 9, "bold"), "e"),
                    (src_str, (f, 9), "w"),
                ],
                is_desc=False,
                pad_bot=4,
            )

        self._cm_apply_selection_style()
        self._cm_refresh_price_box()

    def _cm_make_row(self, key, base_bg, cells, is_desc=False, pad_top=2, pad_bot=2):
        row_f = tk.Frame(self.cm_inner, bg=base_bg)
        row_f.pack(fill="x")
        labels = []
        for c, ((_, w, _, weight), (txt, font, anchor)) in enumerate(zip(self.CM_COLS, cells)):
            row_f.grid_columnconfigure(c, minsize=w, weight=weight)
            kw = {"text": txt, "bg": base_bg, "fg": CHARCOAL, "font": font,
                  "anchor": anchor, "padx": 5, "pady": 1}
            if c == 1 and is_desc:
                kw["wraplength"] = self._cm_wrap
                kw["justify"] = "left"
                kw["anchor"] = "nw"
            elif c == 8 and txt:
                kw["wraplength"] = 182
                kw["justify"] = "left"
            elif c != 1 and is_desc:
                kw["anchor"] = "ne" if anchor == "e" else "nw"
            lbl = tk.Label(row_f, **kw)
            lbl.grid(row=0, column=c, sticky="nsew", pady=(pad_top, pad_bot))
            labels.append(lbl)
            if c == 1 and is_desc:
                self._cm_desc_labels.append(lbl)
        self._cm_row_widgets[key] = (row_f, labels, base_bg)

        def on_click(_e, k=key):
            self.select_cm_row(k)

        def on_dbl(_e, k=key):
            self.select_cm_row(k)
            if k[0] == "price":
                self.cm_price_entry.focus_set()
            else:
                self.cm_edit_selected()

        for w in (row_f, *labels):
            w.bind("<Button-1>", on_click, add="+")
            w.bind("<Double-1>", on_dbl, add="+")
            self._cm_bind_scroll(w)

    def select_cm_row(self, key):
        self.cm_selected = key
        self._cm_apply_selection_style()
        self._cm_refresh_price_box()

    def _cm_apply_selection_style(self):
        for k, (row_f, labels, base_bg) in self._cm_row_widgets.items():
            sel = (k == self.cm_selected)
            bg = self.CM_SEL_BG if sel else base_bg
            fg = WHITE if sel else CHARCOAL
            row_f.configure(bg=bg)
            for lbl in labels:
                lbl.configure(bg=bg, fg=fg)

    def _cm_refresh_price_box(self):
        self._cm_loading_price = True
        try:
            mi = self._cm_active_menu_index()
            menus = self.cm_data().get("menus") or []
            if mi is None or mi >= len(menus):
                self.cm_price_title.config(text="Price per person")
                self.cm_price_var.set("")
                self.cm_price_mode.set("typed")
                self.cm_price_entry.configure(state="disabled")
                self.cm_use_tpl_btn.configure(state="disabled")
                return
            self.cm_price_entry.configure(state="normal")
            self.cm_use_tpl_btn.configure(
                state="normal" if self._cm_templates else "disabled")
            menu = menus[mi]
            mname = menu.get("name") or f"Menu {mi + 1}"
            self.cm_price_title.config(text=f"Price for {mname}")
            src = menu.get("price_source") or "typed"
            self.cm_price_mode.set("template" if src == "template" else "typed")
            p = menu.get("price")
            if p not in (None, ""):
                self.cm_price_var.set(f"{float(p):.2f}" if self.cur not in rules.WHOLE_CURRENCIES
                                      else str(int(round(float(p)))))
            else:
                self.cm_price_var.set("")
            if menu.get("template_name") and menu["template_name"] in [
                    t["name"] for t in self._cm_templates]:
                self.cm_tpl_var.set(menu["template_name"])
            self._cm_update_tpl_hint()
        finally:
            self._cm_loading_price = False

    def _cm_price_mode_changed(self):
        if self._cm_loading_price:
            return
        if self.cm_price_mode.get() == "typed":
            self.cm_price_entry.focus_set()

    def cm_save_typed_price(self):
        if self._cm_loading_price:
            return
        mi = self._cm_active_menu_index()
        if mi is None:
            return
        raw = self.cm_price_var.get().strip()
        try:
            val = parse_box(raw, "Price per person", allow_blank="none", minimum=0)
        except ValueError as e:
            self.say(str(e), bad=True)
            return
        data = self.cm_data()
        menu = data["menus"][mi]
        # Avoid overwriting a template link if focus merely moved through the entry unchanged
        if menu.get("price_source") == "template" and self.cm_price_mode.get() == "template":
            cur_p = menu.get("price")
            if (cur_p is None and val is None) or (
                    cur_p is not None and val is not None and abs(float(cur_p) - float(val)) < 1e-6):
                return
        menu["price"] = val
        menu["price_source"] = "typed"
        menu["template_id"] = None
        menu["template_name"] = ""
        self._cm_save_data(data)
        self.say("All changes save as you make them.")
        self.refresh_cm_rows()

    def cm_use_template_price(self):
        mi = self._cm_active_menu_index()
        if mi is None:
            self.say("Add a menu first.", bad=True)
            return
        idx = self.cm_tpl_cb.current()
        if not (0 <= idx < len(self._cm_templates)):
            self.say("Save a catering template first (Save as Template…).", bad=True)
            return
        tpl = self._cm_templates[idx]
        p = catering.template_price_pp(self.db, tpl["id"])
        if p is None:
            self.say("Could not read that template's price.", bad=True)
            return
        data = self.cm_data()
        menu = data["menus"][mi]
        menu["price"] = float(p)
        menu["price_source"] = "template"
        menu["template_id"] = tpl["id"]
        menu["template_name"] = tpl["name"]
        self._cm_save_data(data)
        self.say(f"Price for {menu['name']} set from {tpl['name']}: {self.money(p)}")
        self.refresh_cm_rows()

    def cm_add_menu(self, name=None):
        if not self.cm_sheet_id:
            self.new_client_menu("Catering Menu")
        data = self.cm_data()
        default_name = f"Menu {len(data['menus']) + 1}"
        name = name if name is not None else ask_text(
            self, "Add Menu", "Menu heading (e.g. Menu 1, Rob's Menu):", default_name)
        if not name or not name.strip():
            return None
        data["menus"].append(catering.new_client_menu_section(name.strip()))
        self._cm_save_data(data)
        mi = len(data["menus"]) - 1
        self.cm_selected = ("menu", mi)
        self.refresh_cm_rows()
        return mi

    def cm_rename_menu(self, mi, name=None):
        data = self.cm_data()
        if not (0 <= mi < len(data["menus"])):
            return
        old = data["menus"][mi].get("name") or f"Menu {mi + 1}"
        name = name if name is not None else ask_text(
            self, "Rename Menu", "Menu heading:", old)
        if not name or not name.strip():
            return
        data["menus"][mi]["name"] = name.strip()
        self._cm_save_data(data)
        self.cm_selected = ("menu", mi)
        self.refresh_cm_rows()

    def cm_add_dish(self):
        if not self.cm_sheet_id:
            self.new_client_menu("Catering Menu")
        data = self.cm_data()
        if not data["menus"]:
            data["menus"].append(catering.new_client_menu_section("Menu 1"))
            self._cm_save_data(data)
            self.cm_selected = ("menu", 0)
        mi = self._cm_active_menu_index()
        return ClientMenuDishDialog(self, mi, None)

    def cm_put_dish(self, mi, dish, di=None):
        data = self.cm_data()
        dishes = data["menus"][mi]["dishes"]
        if di is None:
            dishes.append(dish)
            di = len(dishes) - 1
        else:
            dishes[di] = dish
        self._cm_save_data(data)
        self.cm_selected = ("dish", mi, di)
        self.refresh_cm_rows()
        return di

    def cm_edit_selected(self):
        if not self.cm_selected:
            return None
        kind = self.cm_selected[0]
        mi = self.cm_selected[1]
        if kind == "dish":
            return ClientMenuDishDialog(self, mi, self.cm_selected[2])
        self.cm_rename_menu(mi)
        return None

    def cm_remove_selected(self):
        if not self.cm_selected:
            return
        data = self.cm_data()
        kind = self.cm_selected[0]
        mi = self.cm_selected[1]
        if not (0 <= mi < len(data["menus"])):
            return
        if kind == "dish":
            di = self.cm_selected[2]
            del data["menus"][mi]["dishes"][di]
            self._cm_save_data(data)
            self.cm_selected = ("menu", mi)
            self.refresh_cm_rows()
        else:
            menu = data["menus"][mi]
            if menu.get("dishes") and not confirm(
                    self, "Remove Menu",
                    f"Remove '{menu.get('name')}' and its {len(menu['dishes'])} dish(es)?"):
                return
            del data["menus"][mi]
            self._cm_save_data(data)
            self.cm_selected = ("menu", max(0, mi - 1)) if data["menus"] else None
            self.refresh_cm_rows()

    def cm_move_selected(self, delta):
        if not self.cm_selected:
            return
        data = self.cm_data()
        kind = self.cm_selected[0]
        mi = self.cm_selected[1]
        if kind == "dish":
            dishes = data["menus"][mi]["dishes"]
            di = self.cm_selected[2]
            if not (0 <= di + delta < len(dishes)):
                return
            dishes[di], dishes[di + delta] = dishes[di + delta], dishes[di]
            self._cm_save_data(data)
            self.cm_selected = ("dish", mi, di + delta)
            self.refresh_cm_rows()
        else:
            menus = data["menus"]
            if not (0 <= mi + delta < len(menus)):
                return
            menus[mi], menus[mi + delta] = menus[mi + delta], menus[mi]
            self._cm_save_data(data)
            self.cm_selected = (kind, mi + delta)
            self.refresh_cm_rows()

    def print_client_menu(self, path=None):
        from pathlib import Path
        from tkinter import filedialog, messagebox
        from . import pdf
        if not self.cm_sheet_id:
            self.say("Make a client menu sheet first (New Sheet…).", bad=True)
            return None
        sh = self.db.get_client_menu(self.cm_sheet_id)
        if path is None:
            downloads = Path.home() / "Downloads"
            biz = self.db.restaurant_name() or ""
            fname = f"{biz} - {sh['name']}.pdf" if biz else f"{sh['name']}.pdf"
            path = filedialog.asksaveasfilename(
                parent=self, title="Save Catering Client Menu", defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf")],
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=fname)
        if not path:
            return None
        try:
            pdf.client_menu_pdf(self.db, sh, path)
        except OSError as e:
            messagebox.showerror("Client Menu", "Could not save the PDF there "
                                 f"({e.strerror or 'the file cannot be written'}). "
                                 "Pick another folder.", parent=self)
            return None
        self.say(f"Client menu saved: {path}")
        return path


# ======================================================================================
class _Dialog(tk.Toplevel):
    def __init__(self, scr, title):
        super().__init__(scr)
        self.scr = scr
        self.app = scr.app
        self.title(title)
        self.configure(bg=BG, padx=18, pady=14)
        self.resizable(False, False)
        self.err = tk.Label(self, text="", bg=BG, fg=LOW_FG, font=(self.app.family, 10),
                            wraplength=440, justify="left", anchor="w")

    def finish(self, row):
        self.err.grid(row=row, column=0, columnspan=4, sticky="w", pady=(6, 0))
        b = tk.Frame(self, bg=BG)
        b.grid(row=row + 1, column=0, columnspan=4, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Save", command=self.save).pack(side="left", padx=(0, 6))
        ttk.Button(b, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda e: self.destroy())
        modal(self, self.app)

    def lab(self, r, text, c=0):
        tk.Label(self, text=text, bg=BG, fg=CHARCOAL, font=(self.app.family, 10, "bold"),
                 anchor="w").grid(row=r, column=c, sticky="w", padx=(0, 8), pady=4)


class LineDialog(_Dialog):
    """One cost card line: a recipe, an inventory item or a manual line."""
    def __init__(self, scr, index, above=None):
        super().__init__(scr, "Edit Line" if index is not None else "Add Line")
        self.index, self.above = index, above
        db = scr.db
        line = copy.deepcopy(scr.ev["lines"][index]) if index is not None else \
            catering.new_line("recipe")
        self.recipes = [r for r in db.list_recipes() if not r.get("is_uncosted")]
        self.items = db.list_items()
        self.recipe_labels = self._labels([(r["id"], r["name"]) for r in self.recipes])
        self.item_labels = self._labels([(i["id"], i["description"]) for i in self.items])
        self.kind = tk.StringVar(value=line.get("type") or "recipe")
        self.lab(0, "Type")
        rb = tk.Frame(self, bg=BG)
        rb.grid(row=0, column=1, columnspan=3, sticky="w")
        for k in catering.LINE_TYPES:
            ttk.Radiobutton(rb, text={"recipe": "Recipe", "item": "Inventory Item",
                                      "manual": "Manual (Typed)"}[k], value=k,
                            variable=self.kind, command=self.kind_changed).pack(
                side="left", padx=(0, 10))
        self.src_lab = tk.Label(self, text="Recipe", bg=BG, fg=CHARCOAL,
                                font=(self.app.family, 10, "bold"), anchor="w")
        self.src_lab.grid(row=1, column=0, sticky="w", pady=4)
        self.src = tk.StringVar()
        self.src_cb = searchable_combo(self, self.src, self.recipe_labels.keys(), width=36)
        self.src_cb.grid(row=1, column=1, columnspan=3, sticky="w", pady=4)
        self.src_cb.bind("<<ComboboxSelected>>", lambda e: self.src_changed(), add="+")
        self.lab(2, "Unit")
        self.unit = tk.StringVar(value=line.get("unit") or "")
        self.unit_cb = ttk.Combobox(self, textvariable=self.unit, width=10, state="readonly")
        self.unit_cb.grid(row=2, column=1, sticky="w")
        self.unit_cb.bind("<<ComboboxSelected>>", lambda e: self.preview(), add="+")
        self.lab(3, "Name")
        self.name = tk.StringVar(value=line.get("name") or "")
        self.name_e = ttk.Entry(self, textvariable=self.name, width=30)
        self.name_e.grid(row=3, column=1, columnspan=3, sticky="w")
        self.lab(4, "Cost each")
        self.cost = tk.StringVar(value=num_text(line.get("cost")))
        self.cost_e = ttk.Entry(self, textvariable=self.cost, width=10)
        self.cost_e.grid(row=4, column=1, sticky="w")
        self.lab(5, "Per")
        self.mode = tk.StringVar(value=line.get("mode") or "per_guest")
        mf = tk.Frame(self, bg=BG)
        mf.grid(row=5, column=1, columnspan=3, sticky="w")
        ttk.Radiobutton(mf, text="Per Guest", value="per_guest", variable=self.mode).pack(
            side="left", padx=(0, 10))
        ttk.Radiobutton(mf, text="Fixed Quantity", value="fixed", variable=self.mode).pack(
            side="left")
        self.lab(6, "Qty")
        self.qty = tk.StringVar(value=num_text(line.get("qty") if line.get("qty") is not None
                                               else 1))
        ttk.Entry(self, textvariable=self.qty, width=8).grid(row=6, column=1, sticky="w")
        tk.Label(self, text="Per guest can be a decimal (0.5, 1.5).", bg=BG, fg=STEEL,
                 font=(self.app.family, 9)).grid(row=6, column=2, columnspan=2, sticky="w")
        self.lab(7, "Billing")
        self.billing = tk.StringVar(value=line.get("billing") or "included")
        bf = tk.Frame(self, bg=BG)
        bf.grid(row=7, column=1, columnspan=3, sticky="w")
        ttk.Radiobutton(bf, text="Included in the Price per Person", value="included",
                        variable=self.billing, command=self.preview).pack(side="left",
                                                                          padx=(0, 10))
        ttk.Radiobutton(bf, text="Charged Separately", value="separate",
                        variable=self.billing, command=self.preview).pack(side="left")
        self.lab(8, "Price each")
        self.price = tk.StringVar(value=num_text(line.get("price")))
        self.price_e = ttk.Entry(self, textvariable=self.price, width=10)
        self.price_e.grid(row=8, column=1, sticky="w")
        tk.Label(self, text="Charged separately only. Blank = suggested, 0 = Complimentary.",
                 bg=BG, fg=STEEL, font=(self.app.family, 9)).grid(row=8, column=2, columnspan=2,
                                                                  sticky="w")
        self.info = tk.Label(self, text="", bg=BG, fg=STEEL, font=(self.app.family, 10),
                             anchor="w", justify="left", wraplength=460)
        self.info.grid(row=9, column=0, columnspan=4, sticky="w", pady=(6, 0))
        for v in (self.cost, self.qty, self.price, self.src):
            v.trace_add("write", lambda *_a: self.preview())
        if line.get("ref_id"):
            labels = self.recipe_labels if line["type"] == "recipe" else self.item_labels
            for lab, rid in labels.items():
                if rid == line["ref_id"]:
                    self.src.set(lab)
        self.kind_changed(keep=True)
        self.finish(10)

    @staticmethod
    def _labels(pairs):
        out, seen = {}, {}
        for rid, name in pairs:
            lab = name
            if lab in out:
                lab = f"{name} (#{rid})"
            out[lab] = rid
            seen[name] = rid
        return out

    def kind_changed(self, keep=False):
        k = self.kind.get()
        if not keep:
            self.src.set("")
            self.unit.set("")
        if k == "manual":
            self.src_cb.configure(state="disabled")
            self.name_e.configure(state="normal")
            self.cost_e.configure(state="normal")
            self.unit_cb.configure(state="disabled")
        else:
            labels = self.recipe_labels if k == "recipe" else self.item_labels
            self.src_cb.configure(state="normal", values=list(labels.keys()))
            self.src_cb._all_labels = list(labels.keys())
            self.src_lab.config(text="Recipe" if k == "recipe" else "Inventory item")
            self.name_e.configure(state="disabled")
            self.cost_e.configure(state="disabled")
            self.unit_cb.configure(state="readonly" if k == "item" else "disabled")
        self.src_changed(keep=keep)

    def src_changed(self, keep=True):
        if self.kind.get() == "item":
            rid = self.item_labels.get(self.src.get())
            it = self.scr.db.get_item(rid) if rid else None
            if it:
                from . import costing
                choices = costing.line_unit_choices(self.scr.db, it)
                if it.get("unit") and it["unit"] not in choices:
                    choices = [it["unit"]] + choices
                self.unit_cb.configure(values=choices)
                if self.unit.get() not in choices:
                    self.unit.set(it.get("unit") or (choices[0] if choices else ""))
        self.preview()

    def build(self):
        """The line from the boxes. Raises ValueError with a plain message."""
        k = self.kind.get()
        line = catering.new_line(k)
        if k == "manual":
            name = self.name.get().strip()
            if not name:
                raise ValueError("Type a name for the manual line (e.g. Sheet cake).")
            line["name"] = name
            line["cost"] = parse_box(self.cost.get(), "Cost each", allow_blank=False,
                                     minimum=0)
            line["unit"] = "ea"
        else:
            labels = self.recipe_labels if k == "recipe" else self.item_labels
            rid = labels.get(self.src.get())
            if not rid:
                raise ValueError("Pick a " + ("recipe" if k == "recipe" else "inventory item")
                                 + " from the list.")
            line["ref_id"] = rid
            line["name"] = self.src.get()
            if k == "item":
                line["unit"] = self.unit.get() or None
        line["mode"] = self.mode.get()
        line["qty"] = parse_box(self.qty.get(), "Qty", allow_blank=False, minimum=0)
        line["billing"] = self.billing.get()
        line["price"] = (parse_box(self.price.get(), "Price each", allow_blank="none",
                                   minimum=0) if line["billing"] == "separate" else None)
        return line

    def preview(self):
        try:
            line = self.build()
        except ValueError:
            self.info.config(text="")
            return
        info = catering.line_info(self.scr.db, line)
        if info["error"]:
            self.info.config(text=info["error"], fg=LOW_FG)
            return
        ev = self.scr.ev
        text = f"Cost each before Q: {self.scr.cost4(info['cost'])}"
        if line["type"] == "recipe":
            text += f" (Food Total ÷ {units.fmt(info['portions'])} portions; Q is added once " \
                    "for the whole event)"
        if line["billing"] == "separate":
            sug = catering.suggested_price(info["cost"], float(ev.get("q_pct") or 0),
                                           float(ev.get("fc_pct") or 0), float(ev.get("step") or 0))
            text += f".  Suggested price: {self.scr.money(sug)}"
        self.info.config(text=text, fg=STEEL)

    def save(self):
        try:
            line = self.build()
        except ValueError as e:
            self.err.config(text=str(e))
            return None
        self.destroy()
        return self.scr.put_line(line, self.index, self.above)


class ChargeDialog(_Dialog):
    def __init__(self, scr, index):
        super().__init__(scr, "Edit Charge" if index is not None else "Add Charge")
        self.index = index
        ch = scr.ev["charges"][index] if index is not None else catering.new_charge("")
        self.lab(0, "Name")
        self.name = tk.StringVar(value=ch.get("name") or "")
        ttk.Entry(self, textvariable=self.name, width=32).grid(row=0, column=1, columnspan=3,
                                                                sticky="w")
        self.lab(1, "How")
        self.mode = tk.StringVar(value=ch.get("mode") or "flat")
        mf = tk.Frame(self, bg=BG)
        mf.grid(row=1, column=1, columnspan=3, sticky="w")
        for k, t in catering.CHARGE_MODES.items():
            ttk.Radiobutton(mf, text=t, value=k, variable=self.mode).pack(side="left",
                                                                         padx=(0, 10))
        self.lab(2, "Amount")
        self.amount = tk.StringVar(value=num_text(ch.get("amount")))
        ttk.Entry(self, textvariable=self.amount, width=10).grid(row=2, column=1, sticky="w")
        tk.Label(self, text=f"{scr.cur} for a flat amount, or the % (10 = 10%).", bg=BG,
                 fg=STEEL, font=(self.app.family, 9)).grid(row=2, column=2, columnspan=2,
                                                          sticky="w")
        self.lab(3, "Markup %")
        self.markup = tk.StringVar(value=num_text(ch.get("markup_pct")) if ch.get("markup_pct")
                                   else "")
        ttk.Entry(self, textvariable=self.markup, width=6).grid(row=3, column=1, sticky="w")
        tk.Label(self, text="Optional, on this line only: a $300 DJ + 10% = $330.", bg=BG,
                 fg=STEEL, font=(self.app.family, 9)).grid(row=3, column=2, columnspan=2,
                                                          sticky="w")
        self.finish(4)

    def build(self):
        name = self.name.get().strip()
        if not name:
            raise ValueError("Type a name for the charge (e.g. Labor, DJ).")
        return catering.new_charge(
            name, self.mode.get(),
            parse_box(self.amount.get(), "Amount", minimum=0),
            parse_box(self.markup.get(), "Markup %", minimum=0))

    def save(self):
        try:
            ch = self.build()
        except ValueError as e:
            self.err.config(text=str(e))
            return None
        self.destroy()
        return self.scr.put_charge(ch, self.index)


class RowDialog(_Dialog):
    """One checklist row: an item with a quantity, or a section heading."""
    def __init__(self, scr, index, above=None):
        super().__init__(scr, "Edit Row" if index is not None else "Add Row")
        self.index, self.above = index, above
        row = scr.rows()[index] if index is not None else {"kind": "item", "name": "",
                                                            "qty": None}
        self.lab(0, "Kind")
        self.kind = tk.StringVar(value=row.get("kind") or "item")
        kf = tk.Frame(self, bg=BG)
        kf.grid(row=0, column=1, columnspan=3, sticky="w")
        ttk.Radiobutton(kf, text="Item", value="item", variable=self.kind).pack(side="left",
                                                                                padx=(0, 10))
        ttk.Radiobutton(kf, text="Section Heading", value="section",
                        variable=self.kind).pack(side="left")
        self.lab(1, "Name")
        self.name = tk.StringVar(value=row.get("name") or "")
        ttk.Entry(self, textvariable=self.name, width=32).grid(row=1, column=1, columnspan=3,
                                                                sticky="w")
        self.lab(2, "Qty")
        self.qty = tk.StringVar(value=num_text(row.get("qty")))
        ttk.Entry(self, textvariable=self.qty, width=8).grid(row=2, column=1, sticky="w")
        self.finish(3)

    def build(self):
        name = self.name.get().strip()
        if not name:
            raise ValueError("Type a name (an item like Chafing dish, or a heading like Food).")
        if self.kind.get() == "section":
            return {"kind": "section", "name": name, "qty": None}
        return {"kind": "item", "name": name,
                "qty": parse_box(self.qty.get(), "Qty", allow_blank="none", minimum=0)}

    def save(self):
        try:
            row = self.build()
        except ValueError as e:
            self.err.config(text=str(e))
            return None
        self.destroy()
        return self.scr.put_row(row, self.index, self.above)


class EventListDialog(tk.Toplevel):
    """Saved events and templates: open one, start a new event from a template, or delete."""
    COLS = [("kind", "Type", 80, "w"), ("name", "Event", 200, "w"),
            ("customer", "Customer", 160, "w"), ("date", "Date", 100, "w"),
            ("guests", "Guests", 60, "e"), ("saved", "Last saved", 130, "w")]

    def __init__(self, scr):
        super().__init__(scr)
        self.scr = scr
        self.app = scr.app
        self.title("Saved Events")
        self.configure(bg=BG, padx=16, pady=12)
        tk.Label(self, text="Saved events and templates", bg=BG, fg=CHARCOAL,
                 font=(self.app.family, 13, "bold")).pack(anchor="w")
        tk.Label(self, text="Open an event to change it. Opening a template starts a new event "
                 "with its menu, numbers and charges (customer details start blank).", bg=BG,
                 fg=STEEL, font=(self.app.family, 9), wraplength=720, justify="left").pack(
            anchor="w", pady=(0, 6))
        self.tree = StripedTreeview(self, columns=[c[0] for c in self.COLS], show="headings",
                                    selectmode="browse", height=10)
        for key, title, width, anchor in self.COLS:
            set_heading(self.tree, key, title, width, anchor, stretch=(key == "name"), pad=14)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: self.open_selected())
        self.tree.bind("<Return>", lambda e: self.open_selected())
        b = tk.Frame(self, bg=BG)
        b.pack(fill="x", pady=(8, 0))
        ttk.Button(b, text="Open", command=self.open_selected).pack(side="left")
        ttk.Button(b, text="Delete", command=self.delete_selected).pack(side="left", padx=6)
        ttk.Button(b, text="Close", command=self.destroy).pack(side="right")
        self.refresh()
        modal(self, self.app)

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.scr.db.list_events(False) + self.scr.db.list_events(True)
        for ev in rows:
            d = ev["data"]
            self.tree.insert("", "end", iid=str(ev["id"]), values=(
                "Template" if ev["is_template"] else "Event", ev["name"],
                d.get("customer") or "", d.get("date") or "",
                d.get("headcount") or "", ev.get("updated") or ""))
        kids = self.tree.get_children()
        if kids:
            self.tree.selection_set(kids[0])
            self.tree.focus(kids[0])

    def open_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        self.destroy()
        self.scr.load_event(int(sel[0]))

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        ev = self.scr.db.get_event(int(sel[0]))
        word = "template" if ev["is_template"] else "event"
        if not confirm(self, "Delete", f"Delete the {word} '{ev['name']}'? This can't be undone "
                       "(a backup or restore point still has it)."):
            return
        self.scr.db.delete_event(ev["id"])
        if self.scr.event_id == ev["id"]:
            self.scr.load_data(catering.new_event(self.scr.cur), None)
        self.refresh()


class ClientMenuDishDialog(_Dialog):
    """Add or edit one dish on a Client Menu sheet.

    Picks a recipe for its per-serving macros and lets the operator write longer
    printed wording for the client sheet only. Never changes the recipe or Cost Card.
    """
    NO_RECIPE = "(No recipe linked)"

    def __init__(self, scr, menu_index, dish_index=None):
        super().__init__(scr, "Edit Dish" if dish_index is not None else "Add Dish")
        self.menu_index = menu_index
        self.dish_index = dish_index
        data = scr.cm_data()
        dish = (data["menus"][menu_index]["dishes"][dish_index]
                if dish_index is not None else catering.new_client_menu_dish())

        recipes = sorted(scr.db.list_recipes(), key=lambda r: (r["name"] or "").lower())
        self._recipe_map = {self.NO_RECIPE: None}
        labels = [self.NO_RECIPE]
        seen = {}
        for r in recipes:
            base = r["name"]
            if base in seen:
                seen[base] += 1
                lbl = f"{base} (#{r['id']})"
            else:
                seen[base] = 1
                lbl = base
            self._recipe_map[lbl] = r["id"]
            labels.append(lbl)

        self.lab(0, "Recipe")
        self.recipe_var = tk.StringVar(value=self.NO_RECIPE)
        if dish.get("recipe_id"):
            for lbl, rid in self._recipe_map.items():
                if rid == dish["recipe_id"]:
                    self.recipe_var.set(lbl)
                    break
        self._last_auto_name = self.recipe_var.get()
        self.recipe_cb = searchable_combo(self, self.recipe_var, labels, width=36)
        self.recipe_cb.grid(row=0, column=1, columnspan=2, sticky="w", pady=3)
        self.recipe_cb.bind("<<ComboboxSelected>>", lambda e: self._recipe_changed(), add="+")

        self.lab(1, "Printed wording")
        self.text_w = tk.Text(self, width=46, height=4, wrap="word",
                              font=(self.app.family, 10), bg=WHITE, fg=CHARCOAL)
        self.text_w.grid(row=1, column=1, columnspan=2, sticky="we", pady=3)
        if dish.get("text"):
            self.text_w.insert("1.0", dish["text"])

        tk.Label(self, text="Only changes the wording on this client sheet. The recipe and "
                 "Cost Card stay as they are.", bg=BG, fg=STEEL, font=(self.app.family, 8),
                 anchor="w", justify="left").grid(row=2, column=1, columnspan=2, sticky="w")

        self.macro_lab = tk.Label(self, text="", bg=BG, fg=STEEL, font=(self.app.family, 9),
                                  wraplength=390, justify="left", anchor="w")
        self.macro_lab.grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 0))
        self._update_preview()
        self.finish(4)

    def set_text(self, text):
        self.text_w.delete("1.0", "end")
        self.text_w.insert("1.0", text or "")

    def get_text(self):
        return self.text_w.get("1.0", "end").strip()

    def _recipe_changed(self):
        lbl = self.recipe_var.get()
        rid = self._recipe_map.get(lbl)
        cur_txt = self.get_text()
        if rid and (not cur_txt or cur_txt == self._last_auto_name):
            r = self.scr.db.get_recipe(rid)
            if r:
                self.set_text(r["name"])
                self._last_auto_name = r["name"]
        self._update_preview()

    def _update_preview(self):
        rid = self._recipe_map.get(self.recipe_var.get())
        if not rid:
            self.macro_lab.config(
                text="No recipe linked — macros will stay blank on the client sheet.",
                fg=STEEL)
            return
        info = catering.client_menu_dish_nutrition(self.scr.db, {"recipe_id": rid})
        if info["complete"]:
            c = info["print_cells"]
            self.macro_lab.config(
                text=f"Per serving: {c[0]}, Protein {c[1]}, Fat {c[2]}, Carbs {c[3]}, Sodium {c[4]}",
                fg=CHARCOAL)
        elif info["incomplete"]:
            miss = ", ".join(info["missing_items"][:3])
            more = "…" if len(info["missing_items"]) > 3 else ""
            self.macro_lab.config(
                text=f"* Incomplete ({miss}{more}) — prints with blank macros on the client "
                     "sheet until linked in Inventory.",
                fg=LOW_FG)
        else:
            self.macro_lab.config(
                text="No nutrition data yet — macros will stay blank on the client sheet.",
                fg=STEEL)

    def save(self):
        rid = self._recipe_map.get(self.recipe_var.get())
        text = self.get_text()
        if not text and rid:
            r = self.scr.db.get_recipe(rid)
            text = r["name"] if r else ""
        if not text:
            self.err.config(text="Pick a recipe or type the dish wording.")
            return None
        dish = catering.new_client_menu_dish(recipe_id=rid, text=text)
        self.destroy()
        return self.scr.cm_put_dish(self.menu_index, dish, self.dish_index)
