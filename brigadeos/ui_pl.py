# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.23: Prime Cost & P&L screen and dialogs."""
import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import pl, pl_export, rules
from .ui_common import (BG, CHARCOAL, STEEL, ZEBRA_BG, confirm, modal,
                        money_text, parse_number)

PRIME_BG = "#FFF3C4"
PRIME_BORDER = "#E6C86E"
WARN_DOT = "#E6A800"
RED_DOT = "#C62828"
LINE_RULE = "#D6DBE0"
WHITE = "#FFFFFF"
INDENT_BAR = "#A8BCD0"
MATH_BG = "#FFFDF0"
MATH_BORDER = "#E3D9A8"


def _dot_widget(parent, flag, bg=BG):
    """Small circular status dot (yellow/red). Blank spacer when within target."""
    c = tk.Canvas(parent, width=14, height=14, bg=bg, highlightthickness=0, bd=0)
    if flag == "warn":
        c.create_oval(2, 2, 12, 12, fill=WARN_DOT, outline="#B88200", width=1)
    elif flag == "red":
        c.create_oval(2, 2, 12, 12, fill=RED_DOT, outline="#8A1C12", width=1)
    return c


def _center_dialog(win, app, w=None, h=None):
    win.update_idletasks()
    rw = w or win.winfo_reqwidth()
    rh = h or win.winfo_reqheight()
    px = app.winfo_rootx() + max(0, (app.winfo_width() - rw) // 2)
    py = app.winfo_rooty() + max(0, (app.winfo_height() - rh) // 2)
    win.geometry(f"{rw}x{rh}+{px}+{py}")


def _parse_money_opt(text):
    s = (text or "").strip().replace("$", "").replace(",", "")
    if not s:
        return None
    return parse_number(s)


def _parse_money_zero(text):
    v = _parse_money_opt(text)
    return 0.0 if v is None else v


# ==============================================================================
# Main Prime Cost & P&L Screen
# ==============================================================================

class PLScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.db = app.db
        self.f = app.family

        today = datetime.date.today()
        self.period_type = "month"   # 'week' | 'month' | 'quarter' | 'year'
        self.cur_week_start, _ = pl.week_bounds(today)
        self.cur_year = today.year
        self.cur_month = today.month
        fy_start = self.db.get_pl_fy_start_month()
        self.cur_fy, self.cur_q = pl.quarter_for_month(today.year, today.month, fy_start)

        # Collapsible section state
        self.open_sections = {
            "sales": False,
            "cost_of_sales": False,
            "labor": False,
            "other_controllable": False,
            "non_controllable": False,
        }
        self.open_groups = set()
        self.report = None

        self._build_chrome()
        self.refresh()

    def _build_chrome(self):
        f = self.f
        # Top bar: < Home | Title | Period switchers | Prev / Label / Next
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=18, pady=(12, 6))

        # 0.3.30: grid (instead of pack) so Prev / label / Next can drop to a second row
        # inside this same bar on a narrow window. Column spacing matches the old pack.
        ttk.Button(top, text="< Home", command=self._go_home,
                   style="Small.TButton").grid(row=0, column=0)
        tk.Label(top, text="Prime Cost & P&L", font=(f, 18, "bold"),
                 fg=CHARCOAL, bg=BG).grid(row=0, column=1, padx=(14, 20))

        # Period buttons: Week | Month | Quarter | Year
        pbox = tk.Frame(top, bg=BG)
        pbox.grid(row=0, column=2, sticky="w")
        self.period_btns = {}
        for key, label in (("week", "Week"), ("month", "Month"),
                           ("quarter", "Quarter"), ("year", "Year")):
            b = tk.Button(
                pbox, text=label, font=(f, 10, "bold"),
                relief="solid", bd=1, padx=10, pady=3, cursor="hand2",
                command=lambda k=key: self.set_period_type(k),
            )
            b.pack(side="left", padx=(0, 2))
            self.period_btns[key] = b

        # Prev / Period Label / Next
        nav = tk.Frame(top, bg=BG)
        nav.grid(row=0, column=3, padx=(16, 0), sticky="w")
        top.grid_columnconfigure(4, weight=1)
        ttk.Button(nav, text="< Prev", command=lambda: self.step_period(-1),
                   style="Small.TButton").pack(side="left")
        self.period_lbl = tk.Label(nav, text="", font=(f, 12, "bold"),
                                   fg=CHARCOAL, bg=BG, padx=10)
        self.period_lbl.pack(side="left")
        ttk.Button(nav, text="Next >", command=lambda: self.step_period(1),
                   style="Small.TButton").pack(side="left")
        self.top_bar = top
        self.nav = nav
        # 0.3.30: on a narrow window the Week / Quarter / Year label pushed Next > off
        # the edge. Then Prev / label / Next move to their own row under the title row.
        self._nav_below = False
        top.bind("<Configure>", lambda _e: self.fit_nav(), add="+")
        self.period_lbl.bind("<Configure>", lambda _e: self.fit_nav(), add="+")

        # Action bar
        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=18, pady=(4, 8))

        ttk.Button(act, text="Enter Sales & Purchases...",
                   command=self.open_sales_dialog,
                   style="Small.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(act, text="Labor & Schedule...",
                   command=self.open_labor_dialog,
                   style="Small.TButton").pack(side="left", padx=(0, 6))
        ttk.Button(act, text="Targets & FY...",
                   command=self.open_targets_dialog,
                   style="Small.TButton").pack(side="left", padx=(0, 6))

        ttk.Button(act, text="Export Excel...",
                   command=self.export_excel,
                   style="Small.TButton").pack(side="right")
        ttk.Button(act, text="Save PDF",
                   command=self.save_pdf,
                   style="Small.TButton").pack(side="right", padx=(0, 6))

        tk.Frame(self, bg=LINE_RULE, height=1).pack(fill="x", padx=18)

        # Scrollable main area
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, padx=18, pady=(6, 4))

        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0, bd=0)
        self.vbar = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.vbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.body = tk.Frame(self.canvas, bg=BG)
        self._body_win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._on_body_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel)
        self.canvas.bind_all("<Button-5>", self._on_mousewheel)

        # Status bar
        bot = tk.Frame(self, bg=BG)
        bot.pack(fill="x", padx=18, pady=(2, 8))
        self.status = tk.Label(bot, text="", font=(f, 9), fg=STEEL, bg=BG, anchor="w")
        self.status.pack(side="left", fill="x", expand=True)

    def _on_body_configure(self, _e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, e):
        self.canvas.itemconfigure(self._body_win, width=e.width)

    def _on_mousewheel(self, e):
        if not self.winfo_exists():
            return
        try:
            if e.num == 4:
                self.canvas.yview_scroll(-2, "units")
            elif e.num == 5:
                self.canvas.yview_scroll(2, "units")
            elif getattr(e, "delta", 0):
                self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except tk.TclError:
            pass

    def fit_nav(self):
        """Move Prev / period label / Next to a second row of the top bar only when the
        first row cannot show them (a few squeezed pixels on Next > in Month view stay as is)."""
        top = self.top_bar
        if not top.winfo_exists():
            return
        width = top.winfo_width()
        if width <= 1:
            return
        others = 0
        for c in top.grid_slaves(row=0):
            if c is self.nav:
                continue
            info = c.grid_info()
            px = info.get("padx", 0)
            try:
                px = sum(int(v) for v in top.tk.splitlist(px))
            except Exception:
                px = 2 * int(px)
            others += c.winfo_reqwidth() + px
        room = width - others - 16
        below = self.nav.winfo_reqwidth() > room + 16
        if below == self._nav_below:
            return
        self._nav_below = below
        if below:
            self.nav.grid_configure(row=1, column=0, columnspan=5, padx=(0, 0),
                                    pady=(4, 0), sticky="e")
        else:
            self.nav.grid_configure(row=0, column=3, columnspan=1, padx=(16, 0),
                                    pady=(0, 0), sticky="w")

    def _go_home(self):
        from .ui import HomeScreen
        self.app.show(HomeScreen)

    def destroy(self):
        if not hasattr(self, "canvas"):
            super().destroy()
            return
        try:
            self.canvas.unbind_all("<MouseWheel>")
            self.canvas.unbind_all("<Button-4>")
            self.canvas.unbind_all("<Button-5>")
        except tk.TclError:
            pass
        super().destroy()

    # -- Period navigation --
    def set_period_type(self, ptype):
        self.period_type = ptype
        fy_start = self.db.get_pl_fy_start_month()
        if ptype in ("quarter", "year"):
            self.cur_fy, self.cur_q = pl.quarter_for_month(self.cur_year, self.cur_month, fy_start)
        self.refresh()

    def step_period(self, delta):
        if self.period_type == "week":
            self.cur_week_start += datetime.timedelta(days=7 * delta)
            self.cur_year = self.cur_week_start.year
            self.cur_month = self.cur_week_start.month
        elif self.period_type == "month":
            if delta > 0:
                self.cur_year, self.cur_month = pl.next_month(self.cur_year, self.cur_month)
            else:
                self.cur_year, self.cur_month = pl.prev_month(self.cur_year, self.cur_month)
        elif self.period_type == "quarter":
            q = self.cur_q + delta
            if q < 1:
                self.cur_fy -= 1
                self.cur_q = 4
            elif q > 4:
                self.cur_fy += 1
                self.cur_q = 1
            else:
                self.cur_q = q
        elif self.period_type == "year":
            self.cur_fy += delta
        self.refresh()

    def toggle_section(self, key):
        self.open_sections[key] = not self.open_sections.get(key, False)
        self.refresh()

    def toggle_group(self, gid):
        if gid in self.open_groups:
            self.open_groups.remove(gid)
        else:
            self.open_groups.add(gid)
        self.refresh()

    # -- Render P&L --
    def refresh(self):
        for k, btn in self.period_btns.items():
            if k == self.period_type:
                btn.config(bg="#D9DFE5", fg=CHARCOAL, relief="sunken")
            else:
                btn.config(bg=WHITE, fg=CHARCOAL, relief="solid")

        if self.period_type == "week":
            self.report = pl.compute_week_pl(self.db, self.cur_week_start)
        elif self.period_type == "month":
            self.report = pl.compute_month_pl(self.db, self.cur_year, self.cur_month)
        elif self.period_type == "quarter":
            self.report = pl.compute_quarter_pl(self.db, self.cur_fy, self.cur_q)
        else:
            self.report = pl.compute_year_pl(self.db, self.cur_fy)

        self.period_lbl.config(text=self.report["period_label"])
        self._render_body()

    def _render_body(self):
        for w in self.body.winfo_children():
            w.destroy()

        f = self.f
        cur = (self.db.currency() or "$") or "$"
        rep = self.report
        fl = rep["flags"]

        # Column header row
        hdr = tk.Frame(self.body, bg=BG)
        hdr.pack(fill="x", pady=(4, 4))
        tk.Label(hdr, text="", bg=BG).pack(side="left", fill="x", expand=True)
        tk.Label(hdr, text=cur, font=(f, 10, "bold"), fg=STEEL, bg=BG,
                 width=14, anchor="e").pack(side="left")
        tk.Label(hdr, text="% of sales", font=(f, 10, "bold"), fg=STEEL, bg=BG,
                 width=11, anchor="e").pack(side="left")
        tk.Frame(hdr, bg=BG, width=22).pack(side="left")

        def rule():
            tk.Frame(self.body, bg=LINE_RULE, height=1).pack(fill="x", pady=1)

        def section_row(sec_key, title, amt, pct, flag=None, bold=False):
            is_open = self.open_sections.get(sec_key, False)
            row = tk.Frame(self.body, bg=BG)
            row.pack(fill="x", pady=3)
            prefix = "-" if is_open else "+"
            btn = tk.Button(
                row, text=f" {prefix}  {title}",
                font=(f, 11, "bold" if bold else "normal"),
                bg="#ECEFF2" if is_open else WHITE, fg=CHARCOAL,
                relief="solid", bd=1, padx=8, pady=2, anchor="w", cursor="hand2",
                command=lambda k=sec_key: self.toggle_section(k),
            )
            btn.pack(side="left")
            tk.Label(row, text="", bg=BG).pack(side="left", fill="x", expand=True)
            if not is_open:
                tk.Label(row, text=rules.format_money(amt, cur),
                         font=(f, 11, "bold" if bold else "normal"),
                         fg=CHARCOAL, bg=BG, width=14, anchor="e").pack(side="left")
                tk.Label(row, text=pl.fmt_pct(pct),
                         font=(f, 11, "bold" if bold else "normal"),
                         fg=CHARCOAL, bg=BG, width=11, anchor="e").pack(side="left")
                _dot_widget(row, flag, bg=BG).pack(side="left", padx=(6, 2))
            else:
                tk.Frame(row, bg=BG, width=22).pack(side="left")

        def summary_row(title, amt, pct, flag=None):
            row = tk.Frame(self.body, bg=BG)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=title, font=(f, 11, "bold"),
                     fg=CHARCOAL, bg=BG, padx=6).pack(side="left")
            tk.Label(row, text="", bg=BG).pack(side="left", fill="x", expand=True)
            tk.Label(row, text=rules.format_money(amt, cur), font=(f, 11, "bold"),
                     fg=CHARCOAL, bg=BG, width=14, anchor="e").pack(side="left")
            tk.Label(row, text=pl.fmt_pct(pct), font=(f, 11, "bold"),
                     fg=CHARCOAL, bg=BG, width=11, anchor="e").pack(side="left")
            _dot_widget(row, flag, bg=BG).pack(side="left", padx=(6, 2))

        def detail_box():
            outer = tk.Frame(self.body, bg=BG)
            outer.pack(fill="x", padx=(14, 0), pady=(0, 4))
            tk.Frame(outer, bg=INDENT_BAR, width=3).pack(side="left", fill="y", padx=(0, 10))
            inner = tk.Frame(outer, bg=BG)
            inner.pack(side="left", fill="x", expand=True)
            return inner

        def sub_row(parent, label, amt, pct, bold=False, flag=None, extra_widget=None):
            r = tk.Frame(parent, bg=BG)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=label, font=(f, 10, "bold" if bold else "normal"),
                     fg=CHARCOAL, bg=BG, anchor="w").pack(side="left")
            if extra_widget is not None:
                extra_widget(r)
            tk.Label(r, text="", bg=BG).pack(side="left", fill="x", expand=True)
            tk.Label(r, text=rules.format_money(amt, cur),
                     font=(f, 10, "bold" if bold else "normal"),
                     fg=CHARCOAL, bg=BG, width=14, anchor="e").pack(side="left")
            tk.Label(r, text=pl.fmt_pct(pct),
                     font=(f, 10, "bold" if bold else "normal"),
                     fg=CHARCOAL, bg=BG, width=11, anchor="e").pack(side="left")
            _dot_widget(r, flag, bg=BG).pack(side="left", padx=(6, 2))

        # 1. Sales
        s = rep["sales"]
        rule()
        section_row("sales", "Sales", s["total"], s["total_pct"])
        if self.open_sections["sales"]:
            box = detail_box()
            sub_row(box, "Food Sales", s["food"], s["food_pct"])
            sub_row(box, "Beverage Sales", s["bev"], s["bev_pct"])
            tk.Frame(box, bg=CHARCOAL, height=1).pack(fill="x", pady=2)
            sub_row(box, "Total Sales", s["total"], s["total_pct"], bold=True)

        # 2. Cost of Sales
        c = rep["cost_of_sales"]
        rule()
        section_row("cost_of_sales", "Cost of Sales", c["total"], c["total_pct"],
                    flag=fl["food_cost"] or fl["bev_cost"])
        if self.open_sections["cost_of_sales"]:
            box = detail_box()
            sub_row(box, "Food Cost", c["food"], c["food_pct"], flag=fl["food_cost"])
            sub_row(box, "Beverage Cost", c["bev"], c["bev_pct"], flag=fl["bev_cost"])
            tk.Frame(box, bg=CHARCOAL, height=1).pack(fill="x", pady=2)
            sub_row(box, "Total Cost of Sales", c["total"], c["total_pct"], bold=True)
            if c.get("note"):
                tk.Label(box, text=c["note"], font=(f, 9), fg=STEEL, bg=BG,
                         anchor="w", wraplength=740, justify="left").pack(fill="x", pady=(3, 1))

        # 3. Gross Profit
        rule()
        gp = rep["gross_profit"]
        summary_row("Gross Profit", gp["total"], gp["pct"])

        # 4. Labor
        rule()
        lb = rep["labor"]
        section_row("labor", "Labor", lb["total"], lb["total_pct"], flag=fl["labor"])
        if self.open_sections["labor"]:
            box = detail_box()
            sub_row(box, "Management", lb["management"], lb["management_pct"])
            sub_row(box, "Staff / Hourly", lb["staff"], lb["staff_pct"])
            sub_row(box, f"Payroll Taxes & Benefits ({lb['benefits_pct_rate']:g}%)",
                    lb["benefits"], lb["benefits_pct"])
            tk.Frame(box, bg=CHARCOAL, height=1).pack(fill="x", pady=2)
            sub_row(box, "Total Labor", lb["total"], lb["total_pct"], bold=True, flag=fl["labor"])

            btn_row = tk.Frame(box, bg=BG)
            btn_row.pack(fill="x", pady=(5, 2))
            ttk.Button(btn_row, text="Pay Rates...", command=self.open_pay_rates_dialog,
                       style="Small.TButton").pack(side="left", padx=(0, 6))
            ttk.Button(btn_row, text="Labor & Schedule...", command=self.open_labor_dialog,
                       style="Small.TButton").pack(side="left", padx=(0, 10))
            tk.Label(btn_row, text="Weeks that cross into another month are split by day.",
                     font=(f, 9), fg=STEEL, bg=BG).pack(side="left")

        # 5. PRIME COST highlighted row
        pc = rep["prime_cost"]
        pbar = tk.Frame(self.body, bg=PRIME_BG, highlightbackground=PRIME_BORDER,
                        highlightthickness=1, bd=0)
        pbar.pack(fill="x", pady=(6, 6))
        tk.Label(pbar, text="PRIME COST", font=(f, 12, "bold"),
                 fg=CHARCOAL, bg=PRIME_BG, padx=10, pady=7).pack(side="left")
        tk.Label(pbar, text="Cost of sales + labor", font=(f, 9),
                 fg="#6E5D2B", bg=PRIME_BG).pack(side="left", padx=(2, 0))
        tk.Label(pbar, text="", bg=PRIME_BG).pack(side="left", fill="x", expand=True)
        tk.Label(pbar, text=rules.format_money(pc["total"], cur), font=(f, 12, "bold"),
                 fg=CHARCOAL, bg=PRIME_BG, width=14, anchor="e").pack(side="left")
        tk.Label(pbar, text=pl.fmt_pct(pc["pct"]), font=(f, 12, "bold"),
                 fg=CHARCOAL, bg=PRIME_BG, width=11, anchor="e").pack(side="left")
        _dot_widget(pbar, fl["prime_cost"], bg=PRIME_BG).pack(side="left", padx=(6, 4))

        # 6. Other Controllable Expenses
        self._render_expense_section("other_controllable", "Other Controllable Expenses",
                                     rep["other_controllable"], section_row, detail_box, sub_row)

        # 7. Controllable Income
        rule()
        ci = rep["controllable_income"]
        summary_row("Controllable Income", ci["total"], ci["pct"])

        # 8. Non-Controllable Expenses
        rule()
        self._render_expense_section("non_controllable", "Non-Controllable Expenses",
                                     rep["non_controllable"], section_row, detail_box, sub_row)

        # 9. Operating Income & Net Profit
        rule()
        oi = rep["operating_income"]
        summary_row("Operating Income", oi["total"], oi["pct"])
        rule()
        np = rep["net_profit"]
        summary_row("Net Profit", np["total"], np["pct"])
        rule()

        # Legend
        leg = tk.Frame(self.body, bg=BG)
        leg.pack(fill="x", pady=(6, 8))
        _dot_widget(leg, "warn", bg=BG).pack(side="left")
        _dot_widget(leg, "red", bg=BG).pack(side="left", padx=(2, 6))
        tk.Label(leg, text="Yellow or red = outside the targets your kitchen set (Targets & FY...).",
                 font=(f, 9), fg=STEEL, bg=BG).pack(side="left")

        # 10. Year view Quarterly Breakdown (Q1 - Q4)
        if rep["period_type"] == "year" and rep.get("quarters"):
            self._render_quarterly_breakdown(rep)

    def _render_expense_section(self, sec_key, title, data, section_row, detail_box, sub_row):
        f = self.f
        cur = (self.db.currency() or "$") or "$"
        mk = self.report["editable_month_key"]
        is_editable = (mk is not None)

        section_row(sec_key, title, data["total"], data["pct"])
        if not self.open_sections.get(sec_key, False):
            return

        box = detail_box()
        if self.period_type == "week":
            tk.Label(box, text="Monthly expenses are tracked in Month, Quarter, and Year views.",
                     font=(f, 9), fg=STEEL, bg=BG, anchor="w").pack(fill="x", pady=3)
            return

        for g in data["groups"]:
            gid = g["id"]
            g_open = gid in self.open_groups
            grow = tk.Frame(box, bg=BG)
            grow.pack(fill="x", pady=2)
            prefix = "-" if g_open else "+"
            tk.Button(
                grow, text=f" {prefix}  {g['name']}", font=(f, 10, "bold"),
                bg="#F0F2F5" if g_open else WHITE, fg=CHARCOAL,
                relief="solid", bd=1, padx=6, pady=1, cursor="hand2",
                command=lambda x=gid: self.toggle_group(x),
            ).pack(side="left")
            if is_editable:
                ttk.Button(grow, text="Add Line", style="Small.TButton",
                           command=lambda x=gid, gn=g["name"]: self._add_expense_line(x, gn)).pack(side="left", padx=(6, 0))
            tk.Label(grow, text="", bg=BG).pack(side="left", fill="x", expand=True)
            tk.Label(grow, text=rules.format_money(g["total"], cur), font=(f, 10, "bold"),
                     fg=CHARCOAL, bg=BG, width=14, anchor="e").pack(side="left")
            tk.Label(grow, text=pl.fmt_pct(g["pct"]), font=(f, 10, "bold"),
                     fg=CHARCOAL, bg=BG, width=11, anchor="e").pack(side="left")
            tk.Frame(grow, bg=BG, width=22).pack(side="left")

            if g_open:
                gbox = tk.Frame(box, bg=BG)
                gbox.pack(fill="x", padx=(18, 0), pady=(0, 3))
                for ln in g["lines"]:
                    lrow = tk.Frame(gbox, bg=BG)
                    lrow.pack(fill="x", pady=1)
                    tk.Label(lrow, text=ln["name"], font=(f, 10), fg=CHARCOAL, bg=BG).pack(side="left")
                    if is_editable:
                        ttk.Button(
                            lrow, text="Edit $", style="Small.TButton",
                            command=lambda lid=ln["id"], lname=ln["name"], amt=ln["amount"]:
                                self._edit_expense_amount(lid, lname, amt),
                        ).pack(side="left", padx=(8, 3))
                        ttk.Button(
                            lrow, text="Remove", style="Small.TButton",
                            command=lambda lid=ln["id"], lname=ln["name"]:
                                self._remove_expense_line(lid, lname),
                        ).pack(side="left")
                    tk.Label(lrow, text="", bg=BG).pack(side="left", fill="x", expand=True)
                    tk.Label(lrow, text=rules.format_money(ln["amount"], cur), font=(f, 10),
                             fg=CHARCOAL, bg=BG, width=14, anchor="e").pack(side="left")
                    tk.Label(lrow, text=pl.fmt_pct(ln["pct"]), font=(f, 10),
                             fg=CHARCOAL, bg=BG, width=11, anchor="e").pack(side="left")
                    tk.Frame(lrow, bg=BG, width=22).pack(side="left")

        tk.Frame(box, bg=CHARCOAL, height=1).pack(fill="x", pady=2)
        sub_row(box, f"Total {title}", data["total"], data["pct"], bold=True)

        if is_editable:
            arow = tk.Frame(box, bg=BG)
            arow.pack(fill="x", pady=(4, 2))
            ttk.Button(arow, text="Add Group", style="Small.TButton",
                       command=lambda s=sec_key: self._add_expense_group(s)).pack(side="left")

    def _render_quarterly_breakdown(self, rep):
        f = self.f
        cur = (self.db.currency() or "$") or "$"
        box = tk.LabelFrame(self.body, text="  Quarterly Breakdown (Q1 - Q4)  ",
                            font=(f, 11, "bold"), fg=CHARCOAL, bg=WHITE,
                            bd=1, relief="solid", padx=10, pady=8)
        box.pack(fill="x", pady=(6, 12))

        headers = [("Quarter", "w", 24), ("Sales", "e", 13), ("Food Cost %", "e", 13),
                   ("Labor %", "e", 11), ("Prime Cost %", "e", 13), ("Net Profit", "e", 13)]
        hrow = tk.Frame(box, bg="#E8EDF2")
        hrow.pack(fill="x", pady=(0, 3))
        for text, anc, w in headers:
            tk.Label(hrow, text=text, font=(f, 10, "bold"), fg=CHARCOAL,
                     bg="#E8EDF2", width=w, anchor=anc, padx=4, pady=3).pack(side="left")

        for idx, q in enumerate(rep["quarters"]):
            rbg = ZEBRA_BG if idx % 2 == 1 else WHITE
            r = tk.Frame(box, bg=rbg)
            r.pack(fill="x", pady=1)
            tk.Label(r, text=q["label"], font=(f, 10), fg=CHARCOAL, bg=rbg,
                     width=24, anchor="w", padx=4, pady=2).pack(side="left")
            tk.Label(r, text=rules.format_money(q["sales"], cur), font=(f, 10), fg=CHARCOAL,
                     bg=rbg, width=13, anchor="e", padx=4).pack(side="left")

            def _pct_cell(val, flag, w):
                cf = tk.Frame(r, bg=rbg)
                cf.pack(side="left")
                tk.Label(cf, text=pl.fmt_pct(val), font=(f, 10), fg=CHARCOAL,
                         bg=rbg, width=w - 2, anchor="e").pack(side="left")
                _dot_widget(cf, flag, bg=rbg).pack(side="left", padx=(2, 2))

            _pct_cell(q["food_cost_pct"], q["food_flag"], 13)
            _pct_cell(q["labor_pct"], q["labor_flag"], 11)
            _pct_cell(q["prime_cost_pct"], q["prime_flag"], 13)
            tk.Label(r, text=rules.format_money(q["net_profit"], cur), font=(f, 10, "bold"),
                     fg=CHARCOAL, bg=rbg, width=13, anchor="e", padx=4).pack(side="left")

        # FY Total row
        tk.Frame(box, bg=CHARCOAL, height=1).pack(fill="x", pady=2)
        trow = tk.Frame(box, bg="#EEF2F6")
        trow.pack(fill="x")
        tk.Label(trow, text="Fiscal Year Total", font=(f, 10, "bold"), fg=CHARCOAL,
                 bg="#EEF2F6", width=24, anchor="w", padx=4, pady=3).pack(side="left")
        tk.Label(trow, text=rules.format_money(rep["sales"]["total"], cur), font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="#EEF2F6", width=13, anchor="e", padx=4).pack(side="left")
        tk.Label(trow, text=pl.fmt_pct(rep["cost_of_sales"]["food_pct"]), font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="#EEF2F6", width=13, anchor="e", padx=4).pack(side="left")
        tk.Label(trow, text=pl.fmt_pct(rep["labor"]["total_pct"]), font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="#EEF2F6", width=11, anchor="e", padx=4).pack(side="left")
        tk.Label(trow, text=pl.fmt_pct(rep["prime_cost"]["pct"]), font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="#EEF2F6", width=13, anchor="e", padx=4).pack(side="left")
        tk.Label(trow, text=rules.format_money(rep["net_profit"]["total"], cur), font=(f, 10, "bold"),
                 fg=CHARCOAL, bg="#EEF2F6", width=13, anchor="e", padx=4).pack(side="left")

    # -- Expense editing actions (current/future delete keeps historical months safe) --
    def _edit_expense_amount(self, line_id, line_name, cur_amt):
        mk = self.report["editable_month_key"]
        if not mk:
            return
        val = simpledialog.askstring(
            "Expense Amount",
            f"Enter amount for '{line_name}' ({self.report['period_label']}):",
            initialvalue=money_text(cur_amt, (self.db.currency() or "$")),
            parent=self,
        )
        if val is None:
            return
        try:
            amt = _parse_money_zero(val)
        except ValueError:
            messagebox.showerror("Expense Amount", "Please enter a valid number.", parent=self)
            return
        self.db.set_pl_expense_value(line_id, mk, amt)
        self.status.config(text=f"Saved {line_name} for {self.report['period_label']}.", fg=STEEL)
        self.refresh()

    def _add_expense_line(self, group_id, group_name):
        mk = self.report["editable_month_key"]
        if not mk:
            return
        name = simpledialog.askstring("Add Expense Line", f"New line under '{group_name}':", parent=self)
        if not name or not name.strip():
            return
        self.db.add_pl_expense_line(group_id, name.strip(), active_from=mk)
        self.open_groups.add(group_id)
        self.refresh()

    def _remove_expense_line(self, line_id, line_name):
        mk = self.report["editable_month_key"]
        if not mk:
            return
        if not confirm(self, "Remove Expense Line",
                       f"Remove '{line_name}' from {self.report['period_label']} onward?\n"
                       "Earlier saved months will keep their history."):
            return
        self.db.remove_pl_expense_line(line_id, mk)
        self.refresh()

    def _add_expense_group(self, section):
        mk = self.report["editable_month_key"]
        if not mk:
            return
        name = simpledialog.askstring("Add Expense Group", "New expense group name:", parent=self)
        if not name or not name.strip():
            return
        gid = self.db.add_pl_expense_group(section, name.strip(), active_from=mk)
        self.open_groups.add(gid)
        self.refresh()

    # -- Dialog launchers --
    def open_sales_dialog(self):
        SalesInvoicesDialog(self, self.app, self.cur_week_start, self.cur_year, self.cur_month,
                            on_save=self.refresh)

    def open_labor_dialog(self):
        LaborScheduleDialog(self, self.app, self.cur_week_start, on_save=self.refresh)

    def open_pay_rates_dialog(self):
        PayRatesDialog(self, self.app, self.cur_week_start, on_save=self.refresh)

    def open_targets_dialog(self):
        TargetsFYDialog(self, self.app, on_save=self._on_targets_saved)

    def _on_targets_saved(self):
        fy_start = self.db.get_pl_fy_start_month()
        self.cur_fy, self.cur_q = pl.quarter_for_month(self.cur_year, self.cur_month, fy_start)
        self.refresh()

    # -- Exports --
    def save_pdf(self):
        downloads = Path.home() / "Downloads"
        stem = "Prime_Cost_PL_" + self.report["period_label"].replace(" ", "_").replace("/", "-")
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialdir=str(downloads if downloads.is_dir() else Path.home()),
            initialfile=stem + ".pdf",
        )
        if not path:
            return
        try:
            pl_export.pl_pdf(self.db, self.report, path)
        except OSError as e:
            messagebox.showerror("Save PDF", f"Could not save PDF: {e}", parent=self)
            return
        self.status.config(text=f"Saved PDF: {path}", fg=STEEL)

    def export_excel(self):
        downloads = Path.home() / "Downloads"
        stem = "Prime_Cost_PL_" + self.report["period_label"].replace(" ", "_").replace("/", "-")
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".xlsx", filetypes=[("Excel Workbook", "*.xlsx")],
            initialdir=str(downloads if downloads.is_dir() else Path.home()),
            initialfile=stem + ".xlsx",
        )
        if not path:
            return
        try:
            pl_export.pl_excel(self.db, self.report, path)
        except OSError as e:
            messagebox.showerror("Export Excel", f"Could not save Excel file: {e}", parent=self)
            return
        self.status.config(text=f"Saved Excel: {path}", fg=STEEL)


# ==============================================================================
# 0.3.24: Enter Sales & Purchases... Dialog
# Daily Sales tab (Sun-Sat grid + Month Inv + Week override) and
# Invoices & Purchases tab (Purchase Log: one invoice or receipt per row).
# ==============================================================================

PURCHASE_TYPES = [
    ("food_direct", "Food - Direct"),
    ("food_storeroom", "Food - Storeroom"),
    ("beverage", "Beverage"),
]
PURCHASE_TYPE_LABEL = dict(PURCHASE_TYPES)
PURCHASE_LABEL_TYPE = {lbl: key for key, lbl in PURCHASE_TYPES}
VENDOR_PRESETS = ["Prime Vendor", "Coca-Cola", "Local / Specialty", "Grocery Run"]


def _bind_select_all_on_focus(entry):
    """0.3.24: clicking or tabbing into a money box selects what is there, so typing
    8000 over 0.00 replaces it instead of making 80000.00. after_idle lets the click
    place its cursor first, then selects everything."""
    def select_all(_e=None):
        def do():
            try:
                if entry.winfo_exists() and str(entry.cget("state")) != "disabled":
                    entry.select_range(0, "end")
                    entry.icursor("end")
            except tk.TclError:
                pass
        entry.after_idle(do)
    entry.bind("<FocusIn>", select_all, add="+")
    entry.bind("<Button-1>", select_all, add="+")
    return entry


class PurchaseEditDialog(tk.Toplevel):
    """Edit one logged invoice or receipt."""
    def __init__(self, parent, app, row, on_save=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.row = row
        self.on_save = on_save
        self.title("Edit Purchase")
        self.configure(bg=BG)
        self.resizable(False, False)
        f = app.family
        pad = tk.Frame(self, bg=BG, padx=16, pady=12)
        pad.pack(fill="both", expand=True)
        tk.Label(pad, text="Edit Purchase", font=(f, 13, "bold"), fg=CHARCOAL, bg=BG).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        cur = (self.db.currency() or "$") or "$"
        self.date_var = tk.StringVar(value=row["purchase_date"])
        self.vendor_var = tk.StringVar(value=row["vendor"])
        self.type_var = tk.StringVar(value=PURCHASE_TYPE_LABEL.get(row["category"], "Food - Direct"))
        self.amount_var = tk.StringVar(value=money_text(row["amount"], cur))
        self.note_var = tk.StringVar(value=row["note"])
        labels = ["Date (YYYY-MM-DD):", "Vendor / Source:", "Type:", f"Amount ({cur}):",
                  "Invoice # / Note:"]
        widgets = [
            ttk.Entry(pad, textvariable=self.date_var, width=24),
            ttk.Combobox(pad, textvariable=self.vendor_var, values=VENDOR_PRESETS, width=24),
            ttk.Combobox(pad, textvariable=self.type_var, values=[l for _, l in PURCHASE_TYPES],
                         state="readonly", width=24),
            ttk.Entry(pad, textvariable=self.amount_var, width=24, justify="right"),
            ttk.Entry(pad, textvariable=self.note_var, width=24),
        ]
        for i, (lbl, w) in enumerate(zip(labels, widgets), 1):
            tk.Label(pad, text=lbl, font=(f, 10), fg=CHARCOAL, bg=BG).grid(
                row=i, column=0, sticky="e", padx=(0, 8), pady=3)
            w.grid(row=i, column=1, sticky="w", pady=3)
        _bind_select_all_on_focus(widgets[3])
        btns = tk.Frame(pad, bg=BG)
        btns.grid(row=6, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Save", command=self._save).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda _e: self._save())
        _center_dialog(self, app)
        modal(self, app)

    def _save(self):
        try:
            amount = _parse_money_opt(self.amount_var.get())
            if amount is None:
                raise ValueError("Please type the amount.")
            cat = PURCHASE_LABEL_TYPE.get(self.type_var.get())
            self.db.update_pl_purchase(self.row["id"], self.date_var.get(), self.vendor_var.get(),
                                       cat, amount, self.note_var.get())
        except ValueError as e:
            messagebox.showerror("Edit Purchase", str(e), parent=self)
            return
        if self.on_save:
            self.on_save()
        self.destroy()


class SalesInvoicesDialog(tk.Toplevel):
    """Enter Sales & Purchases (kept the 0.3.23 class name so older callers still work)."""
    ROWS = [
        ("food_sales", "Food Sales"),
        ("bev_sales", "Beverage Sales"),
    ]

    def __init__(self, parent, app, week_start, year, month, on_save=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.f = app.family
        self.on_save = on_save
        self.week_start, _ = pl.week_bounds(week_start)
        self.year = year
        self.month = month

        self.title("Enter Sales & Purchases")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._build_ui()
        self._load_week()
        self._load_month_meta()
        self._refresh_purchases()
        _center_dialog(self, app)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        pad = tk.Frame(self, bg=BG, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        # Header + Week navigation
        top = tk.Frame(pad, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Enter Sales & Purchases",
                 font=(f, 14, "bold"), fg=CHARCOAL, bg=BG).pack(side="left")

        nav = tk.Frame(top, bg=BG)
        nav.pack(side="right")
        ttk.Button(nav, text="< Prev Week", style="Small.TButton",
                   command=lambda: self._step_week(-1)).pack(side="left")
        self.week_lbl = tk.Label(nav, text="", font=(f, 10, "bold"),
                                 fg=CHARCOAL, bg=BG, padx=8)
        self.week_lbl.pack(side="left")
        ttk.Button(nav, text="Next Week >", style="Small.TButton",
                   command=lambda: self._step_week(1)).pack(side="left")

        # Bottom buttons packed BEFORE the expanding notebook so they are never clipped
        btns = tk.Frame(pad, bg=BG)
        btns.pack(side="bottom", fill="x", pady=(10, 0))
        ttk.Button(btns, text="Close", command=self._close).pack(side="right")
        ttk.Button(btns, text="Save", command=self._save).pack(side="right", padx=(0, 8))

        self.nb = ttk.Notebook(pad)
        self.nb.pack(fill="both", expand=True)
        self.tab_sales = tk.Frame(self.nb, bg=BG, padx=10, pady=10)
        self.tab_purch = tk.Frame(self.nb, bg=BG, padx=10, pady=10)
        self.nb.add(self.tab_sales, text="  Daily Sales  ")
        self.nb.add(self.tab_purch, text="  Invoices & Purchases  ")
        self._build_sales_tab()
        self._build_purchases_tab()

    # ---- Daily Sales tab ----
    def _build_sales_tab(self):
        f = self.f
        pad = self.tab_sales
        grid = tk.Frame(pad, bg=WHITE, bd=1, relief="solid", padx=8, pady=8)
        grid.pack(fill="x", pady=(0, 6))

        tk.Label(grid, text="Line", font=(f, 10, "bold"), fg=CHARCOAL, bg=WHITE,
                 width=20, anchor="w").grid(row=0, column=0, padx=4, pady=3, sticky="w")
        self.day_hdrs = []
        for i in range(7):
            lbl = tk.Label(grid, text="", font=(f, 9, "bold"), fg=CHARCOAL, bg=WHITE, width=10)
            lbl.grid(row=0, column=i + 1, padx=2, pady=3)
            self.day_hdrs.append(lbl)
        tk.Label(grid, text="Week Total", font=(f, 10, "bold"), fg=CHARCOAL, bg=WHITE,
                 width=12, anchor="e").grid(row=0, column=8, padx=4, pady=3, sticky="e")

        self.vars = {}
        self.tot_lbls = {}
        for r_idx, (field, label) in enumerate(self.ROWS, 1):
            tk.Label(grid, text=label, font=(f, 10), fg=CHARCOAL, bg=WHITE,
                     anchor="w").grid(row=r_idx, column=0, padx=4, pady=4, sticky="w")
            row_vars = []
            for d_idx in range(7):
                v = tk.StringVar()
                v.trace_add("write", lambda *_a, fld=field: self._update_row_total(fld))
                e = ttk.Entry(grid, textvariable=v, width=9, justify="right")
                e.grid(row=r_idx, column=d_idx + 1, padx=2, pady=3)
                _bind_select_all_on_focus(e)
                row_vars.append(v)
            self.vars[field] = row_vars
            tl = tk.Label(grid, text="0.00", font=(f, 10, "bold"), fg=CHARCOAL, bg=WHITE,
                          width=12, anchor="e")
            tl.grid(row=r_idx, column=8, padx=4, pady=3, sticky="e")
            self.tot_lbls[field] = tl

        tk.Label(pad, text="Food and beverage purchases are logged one invoice at a time on the "
                          "Invoices & Purchases tab.",
                 font=(f, 9), fg=STEEL, bg=BG, anchor="w").pack(fill="x", pady=(0, 8))

        # Week food cost manual override
        wbox = tk.LabelFrame(pad, text="  Week Food Cost Override (optional)  ",
                             font=(f, 10, "bold"), fg=CHARCOAL, bg=BG, padx=10, pady=6)
        wbox.pack(fill="x", pady=(0, 8))
        tk.Label(wbox, text="Leave blank to use Daily Pull Sheet pulls + Food Purchases (Direct). "
                            "Or type a manual week food cost:",
                 font=(f, 9), fg=STEEL, bg=BG).pack(side="left", padx=(0, 8))
        self.override_var = tk.StringVar()
        ov = ttk.Entry(wbox, textvariable=self.override_var, width=12, justify="right")
        ov.pack(side="left")
        _bind_select_all_on_focus(ov)

        # Month Inventory & Staff/Comp Meals
        mbox = tk.LabelFrame(
            pad, text=f"  Month Inventory & Deductions ({pl.format_month_full_label(self.year, self.month)})  ",
            font=(f, 10, "bold"), fg=CHARCOAL, bg=BG, padx=10, pady=8,
        )
        mbox.pack(fill="x", pady=(0, 4))

        self.m_vars = {k: tk.StringVar() for k in (
            "beg_food_inv", "end_food_inv", "beg_bev_inv", "end_bev_inv", "staff_meals", "comp_meals"
        )}
        fields = [
            ("beg_food_inv", "Beginning Food Inv", 0, 0),
            ("end_food_inv", "Ending Food Inv", 0, 2),
            ("staff_meals", "Staff Meals", 0, 4),
            ("beg_bev_inv", "Beginning Bev Inv", 1, 0),
            ("end_bev_inv", "Ending Bev Inv", 1, 2),
            ("comp_meals", "Comp Meals", 1, 4),
        ]
        for key, lbl, r, c in fields:
            tk.Label(mbox, text=lbl + ":", font=(f, 9), fg=CHARCOAL, bg=BG).grid(
                row=r, column=c, sticky="e", padx=(4, 4), pady=3)
            e = ttk.Entry(mbox, textvariable=self.m_vars[key], width=11, justify="right")
            e.grid(row=r, column=c + 1, sticky="w", padx=(0, 10), pady=3)
            _bind_select_all_on_focus(e)

        live = pl.live_inventory_valuation(self.db)
        cur = (self.db.currency() or "$") or "$"
        inv_bar = tk.Frame(mbox, bg=BG)
        inv_bar.grid(row=2, column=0, columnspan=6, sticky="ew", pady=(6, 0))
        ttk.Button(inv_bar, text="Fill Ending Inv from Inventory Count",
                   style="Small.TButton", command=self._fill_from_count).pack(side="left")
        tk.Label(
            inv_bar,
            text=f"Current Inventory Count valuation: Food {rules.format_money(live['food_value'], cur)}, "
                 f"Bar {rules.format_money(live['bev_value'], cur)}",
            font=(f, 9), fg=STEEL, bg=BG,
        ).pack(side="left", padx=(10, 0))

    # ---- Invoices & Purchases tab ----
    def _default_purchase_date(self):
        days = pl.week_days(self.week_start)
        today = datetime.date.today()
        return today if days[0] <= today <= days[-1] else days[0]

    def _build_purchases_tab(self):
        f = self.f
        cur = (self.db.currency() or "$") or "$"
        tab = self.tab_purch
        qbox = tk.LabelFrame(tab, text="  Log a Purchase (one invoice or receipt at a time)  ",
                             font=(f, 10, "bold"), fg=CHARCOAL, bg=BG, padx=10, pady=8)
        qbox.pack(fill="x", pady=(0, 10))
        heads = ["Date", "Vendor / Source", "Type", f"Amount ({cur})", "Invoice # / Note (optional)"]
        for c, h in enumerate(heads):
            tk.Label(qbox, text=h, font=(f, 9, "bold"), fg=CHARCOAL, bg=BG, anchor="w").grid(
                row=0, column=c, sticky="w", padx=(0, 8), pady=(0, 2))
        self.p_date_var = tk.StringVar(value=self._default_purchase_date().isoformat())
        self.p_vendor_var = tk.StringVar()
        self.p_type_var = tk.StringVar(value="Food - Direct")
        self.p_amount_var = tk.StringVar(value="")
        self.p_note_var = tk.StringVar()
        ttk.Entry(qbox, textvariable=self.p_date_var, width=11).grid(
            row=1, column=0, sticky="w", padx=(0, 8))
        ttk.Combobox(qbox, textvariable=self.p_vendor_var, values=VENDOR_PRESETS, width=20).grid(
            row=1, column=1, sticky="w", padx=(0, 8))
        ttk.Combobox(qbox, textvariable=self.p_type_var, values=[l for _, l in PURCHASE_TYPES],
                     state="readonly", width=16).grid(row=1, column=2, sticky="w", padx=(0, 8))
        amt = ttk.Entry(qbox, textvariable=self.p_amount_var, width=11, justify="right")
        amt.grid(row=1, column=3, sticky="w", padx=(0, 8))
        _bind_select_all_on_focus(amt)
        note = ttk.Entry(qbox, textvariable=self.p_note_var, width=22)
        note.grid(row=1, column=4, sticky="w", padx=(0, 8))
        ttk.Button(qbox, text="Add Purchase", style="Small.TButton",
                   command=self._add_purchase).grid(row=1, column=5, sticky="w")
        for w in qbox.winfo_children():
            if isinstance(w, (ttk.Entry, ttk.Combobox)):
                w.bind("<Return>", lambda _e: self._add_purchase(), add="+")
        tk.Label(qbox, text="Pick a vendor from the list or type your own. "
                            "Amount starts blank: just click and type.",
                 font=(f, 9), fg=STEEL, bg=BG, anchor="w").grid(
                     row=2, column=0, columnspan=6, sticky="w", pady=(6, 0))

        fbar = tk.Frame(tab, bg=BG)
        fbar.pack(fill="x", pady=(0, 6))
        tk.Label(fbar, text="Show:", font=(f, 9, "bold"), fg=CHARCOAL, bg=BG).pack(
            side="left", padx=(0, 6))
        self.p_period = tk.StringVar(value="week")
        self.p_filter_btns = {}
        for val in ("week", "month"):
            b = tk.Radiobutton(fbar, text="", value=val, variable=self.p_period, indicatoron=False,
                               font=(f, 10), padx=12, pady=3, bg=WHITE, fg=CHARCOAL,
                               selectcolor="#D6E4F0", activebackground="#E8EEF4", relief="groove",
                               bd=1, highlightthickness=1, takefocus=False,
                               command=self._refresh_purchases)
            b.pack(side="left", padx=(0, 6))
            self.p_filter_btns[val] = b
        ttk.Button(fbar, text="Remove", style="Small.TButton",
                   command=self._remove_purchase).pack(side="right")
        ttk.Button(fbar, text="Edit", style="Small.TButton",
                   command=self._edit_purchase).pack(side="right", padx=(0, 6))

        cols = ("date", "vendor", "type", "amount", "note")
        wrap = tk.Frame(tab, bg=WHITE)
        wrap.pack(fill="both", expand=True)
        self.p_tree = ttk.Treeview(wrap, columns=cols, show="headings", height=6,
                                   selectmode="browse")
        for cid, txt, w, anc in (("date", "Date", 100, "w"), ("vendor", "Vendor / Source", 230, "w"),
                                 ("type", "Type", 150, "w"), ("amount", "Amount", 110, "e"),
                                 ("note", "Invoice # / Note", 230, "w")):
            self.p_tree.heading(cid, text=txt)
            self.p_tree.column(cid, width=w, anchor=anc, stretch=True)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.p_tree.yview)
        self.p_tree.configure(yscrollcommand=sb.set)
        self.p_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.p_tree.tag_configure("odd", background=ZEBRA_BG)
        self.p_tree.bind("<Double-1>", lambda _e: self._edit_purchase())

        self.p_tot_box = tk.LabelFrame(tab, text="", font=(f, 10, "bold"), fg=CHARCOAL, bg=BG,
                                      padx=10, pady=6)
        self.p_tot_box.pack(fill="x", pady=(8, 2))
        self.p_tot_lbls = {}
        tots = [
            ("food_direct", "Food - Direct (feeds Week & Month):", 0, 0),
            ("food_storeroom", "Food - Storeroom (feeds Month):", 1, 0),
            ("food_all", "All Food Purchases:", 0, 2),
            ("beverage", "Beverage Purchases:", 1, 2),
        ]
        for key, lbl, r, c in tots:
            tk.Label(self.p_tot_box, text=lbl, font=(f, 9), fg=CHARCOAL, bg=BG, anchor="e").grid(
                row=r, column=c, sticky="e", padx=(4, 6), pady=2)
            v = tk.Label(self.p_tot_box, text="", font=(f, 10, "bold"), fg=CHARCOAL, bg=BG,
                         width=12, anchor="e")
            v.grid(row=r, column=c + 1, sticky="e", padx=(0, 30), pady=2)
            self.p_tot_lbls[key] = v

    def _purchase_period(self):
        """(start, end, short label) for the selected filter."""
        if self.p_period.get() == "month":
            first, last = pl.month_bounds(self.year, self.month)
            name = f"{pl.MONTH_SHORT[self.month - 1]} {self.year}"
            return first, last, f"This Month ({name})", f"This Month ({pl.MONTH_NAMES[self.month - 1]} {self.year})"
        days = pl.week_days(self.week_start)
        a, b = days[0], days[-1]
        if a.month == b.month:
            span = f"{pl.MONTH_SHORT[a.month - 1]} {a.day} - {b.day}"
        else:
            span = f"{pl.MONTH_SHORT[a.month - 1]} {a.day} - {pl.MONTH_SHORT[b.month - 1]} {b.day}"
        return a, b, f"This Week ({span})", f"This Week ({span})"

    def _refresh_purchases(self):
        first, last, week_or_month, tot_label = self._purchase_period()
        days = pl.week_days(self.week_start)
        a, b = days[0], days[-1]
        if a.month == b.month:
            wspan = f"{pl.MONTH_SHORT[a.month - 1]} {a.day} - {b.day}"
        else:
            wspan = f"{pl.MONTH_SHORT[a.month - 1]} {a.day} - {pl.MONTH_SHORT[b.month - 1]} {b.day}"
        self.p_filter_btns["week"].config(text=f"This Week ({wspan})")
        self.p_filter_btns["month"].config(
            text=f"This Month ({pl.MONTH_SHORT[self.month - 1]} {self.year})")
        cur = (self.db.currency() or "$") or "$"
        sel = self.p_tree.selection()
        for i in self.p_tree.get_children():
            self.p_tree.delete(i)
        for n, r in enumerate(self.db.list_pl_purchases(first.isoformat(), last.isoformat())):
            self.p_tree.insert("", "end", iid=str(r["id"]), values=(
                r["purchase_date"], r["vendor"], PURCHASE_TYPE_LABEL.get(r["category"], r["category"]),
                rules.format_money(r["amount"], cur), ("  " + r["note"]) if r["note"] else "",
            ), tags=("odd",) if n % 2 else ())
        for s in sel:
            if self.p_tree.exists(s):
                self.p_tree.selection_set(s)
        buy = pl.purchases_for_range(self.db, first, last)
        for key, lbl in self.p_tot_lbls.items():
            lbl.config(text=rules.format_money(buy[key], cur))
        self.p_tot_box.config(text=f"  Totals for {tot_label}  ")

    def _add_purchase(self):
        try:
            amount = _parse_money_opt(self.p_amount_var.get())
            if amount is None:
                raise ValueError("Please type the amount.")
            cat = PURCHASE_LABEL_TYPE.get(self.p_type_var.get())
            new_id = self.db.add_pl_purchase(self.p_date_var.get(), self.p_vendor_var.get(), cat,
                                             amount, self.p_note_var.get())
        except ValueError as e:
            messagebox.showerror("Invoices & Purchases", str(e), parent=self)
            return
        self.p_vendor_var.set("")
        self.p_amount_var.set("")
        self.p_note_var.set("")
        self._refresh_purchases()
        if self.p_tree.exists(str(new_id)):
            self.p_tree.selection_set(str(new_id))
            self.p_tree.see(str(new_id))
        self._notify()

    def _selected_purchase(self):
        sel = self.p_tree.selection()
        if not sel:
            messagebox.showinfo("Invoices & Purchases", "Pick a purchase in the list first.",
                                parent=self)
            return None
        return self.db.get_pl_purchase(int(sel[0]))

    def _edit_purchase(self):
        row = self._selected_purchase()
        if row:
            PurchaseEditDialog(self, self.app, row, on_save=self._after_purchase_change)

    def _remove_purchase(self):
        row = self._selected_purchase()
        if not row:
            return
        cur = (self.db.currency() or "$") or "$"
        what = row["vendor"] or PURCHASE_TYPE_LABEL.get(row["category"], "purchase")
        if confirm(self, "Remove Purchase",
                   f"Remove {what} {rules.format_money(row['amount'], cur)} "
                   f"on {row['purchase_date']}?"):
            self.db.delete_pl_purchase(row["id"])
            self._after_purchase_change()

    def _after_purchase_change(self):
        self._refresh_purchases()
        self._notify()

    def _notify(self):
        if self.on_save:
            self.on_save()

    def _step_week(self, delta):
        try:
            self._save_week_silent()
        except ValueError as e:
            messagebox.showerror("Enter Sales & Purchases", f"Check your numbers: {e}", parent=self)
            return
        self._notify()
        self.week_start += datetime.timedelta(days=7 * delta)
        self._load_week()
        # keep the purchase date inside the week now shown
        self.p_date_var.set(self._default_purchase_date().isoformat())
        self._refresh_purchases()

    def _load_week(self):
        days = pl.week_days(self.week_start)
        day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        self.week_lbl.config(text=pl.format_week_label(self.week_start))
        for i, d in enumerate(days):
            self.day_hdrs[i].config(text=f"{day_names[i]}\n{pl.MONTH_SHORT[d.month - 1]} {d.day}")
        saved = self.db.list_pl_daily_sales(days[0].isoformat(), days[-1].isoformat())
        cur = (self.db.currency() or "$") or "$"
        for field, _ in self.ROWS:
            for i, d in enumerate(days):
                row = saved.get(d.isoformat())
                val = row[field] if row else 0.0
                self.vars[field][i].set("" if abs(val) < 1e-9 else money_text(val, cur))
            self._update_row_total(field)

        wmeta = self.db.get_pl_week_meta(days[0].isoformat())
        ov = wmeta["food_cost_override"]
        self.override_var.set("" if ov is None else money_text(ov, cur))

    def _load_month_meta(self):
        mk = pl.month_key(self.year, self.month)
        meta = self.db.get_pl_month_meta(mk)
        resolved = pl.resolve_month_inventory(self.db, self.year, self.month)
        cur = (self.db.currency() or "$") or "$"
        for k in ("beg_food_inv", "end_food_inv", "beg_bev_inv", "end_bev_inv"):
            v = meta[k] if meta[k] is not None else resolved[k]
            self.m_vars[k].set("" if v is None else money_text(v, cur))
        for k in ("staff_meals", "comp_meals"):
            v = meta[k] or 0.0
            self.m_vars[k].set("" if abs(v) < 1e-9 else money_text(v, cur))

    def _fill_from_count(self):
        live = pl.live_inventory_valuation(self.db)
        cur = (self.db.currency() or "$") or "$"
        self.m_vars["end_food_inv"].set(money_text(live["food_value"], cur))
        self.m_vars["end_bev_inv"].set(money_text(live["bev_value"], cur))
        mk = pl.month_key(self.year, self.month)
        self.db.save_pl_inventory_snapshot(mk, live["food_value"], live["bev_value"])

    def _update_row_total(self, field):
        tot = 0.0
        for v in self.vars[field]:
            try:
                tot += _parse_money_zero(v.get())
            except ValueError:
                pass
        self.tot_lbls[field].config(text=rules.format_money(tot, (self.db.currency() or "$")))

    def _save_week_silent(self):
        """Save the sales grid. 0.3.24: the old daily invoice columns are written back
        unchanged, so saving sales never wipes 0.3.23 invoice totals."""
        days = pl.week_days(self.week_start)
        saved = self.db.list_pl_daily_sales(days[0].isoformat(), days[-1].isoformat())
        for i, d in enumerate(days):
            old = saved.get(d.isoformat()) or {}
            vals = {field: _parse_money_zero(self.vars[field][i].get()) for field, _ in self.ROWS}
            self.db.save_pl_daily_sale(
                d.isoformat(),
                direct_food_invoices=old.get("direct_food_invoices", 0.0),
                bev_invoices=old.get("bev_invoices", 0.0),
                notes=old.get("notes", ""),
                **vals)
        ov = _parse_money_opt(self.override_var.get())
        self.db.save_pl_week_meta(days[0].isoformat(), food_cost_override=ov)

    def _save_all(self):
        self._save_week_silent()
        mk = pl.month_key(self.year, self.month)
        self.db.save_pl_month_meta(
            mk,
            beg_food_inv=_parse_money_opt(self.m_vars["beg_food_inv"].get()),
            end_food_inv=_parse_money_opt(self.m_vars["end_food_inv"].get()),
            beg_bev_inv=_parse_money_opt(self.m_vars["beg_bev_inv"].get()),
            end_bev_inv=_parse_money_opt(self.m_vars["end_bev_inv"].get()),
            staff_meals=_parse_money_zero(self.m_vars["staff_meals"].get()),
            comp_meals=_parse_money_zero(self.m_vars["comp_meals"].get()),
        )

    def _save(self):
        try:
            self._save_all()
        except ValueError as e:
            messagebox.showerror("Enter Sales & Purchases", f"Check your numbers: {e}", parent=self)
            return
        self._notify()
        self.destroy()

    def _close(self):
        # Purchases are saved as they are added; keep typed sales too, like Labor & Schedule.
        try:
            self._save_all()
        except ValueError:
            pass
        self._notify()
        self.destroy()


# ==============================================================================
# Labor & Schedule... Dialog (NO WAGES ON SCREEN OR PRINT!)
# ==============================================================================

class LaborScheduleDialog(tk.Toplevel):
    def __init__(self, parent, app, week_start, on_save=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.f = app.family
        self.on_save = on_save
        self.week_start, _ = pl.week_bounds(week_start)

        self.title("Labor & Schedule")
        self.configure(bg=BG)
        # 0.3.24: a little larger, and shrinkable only down to a size that still fits
        self.geometry("920x600")
        self.minsize(820, 520)

        self._build_ui()
        self._refresh_employees()
        self._load_schedule()
        _center_dialog(self, app, 920, 600)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(10, 4))
        tk.Label(top, text="Labor & Schedule", font=(f, 15, "bold"),
                 fg=CHARCOAL, bg=BG).pack(side="left")
        tk.Label(top, text="Hours only - no wages or salaries shown here",
                 font=(f, 9), fg=STEEL, bg=BG).pack(side="right")

        # 0.3.24: bottom Close bar packed BEFORE the expanding notebook, so Windows
        # display scaling (125%/150%) can never push Close off the bottom.
        bot = tk.Frame(self, bg=BG)
        bot.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        ttk.Button(bot, text="Close", command=self._close).pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        self.tab_emp = tk.Frame(self.nb, bg=WHITE, padx=12, pady=10)
        self.tab_sch = tk.Frame(self.nb, bg=WHITE, padx=12, pady=10)
        self.nb.add(self.tab_emp, text="  Employees  ")
        self.nb.add(self.tab_sch, text="  Weekly Schedule  ")

        self._build_employees_tab()
        self._build_schedule_tab()

    def _build_employees_tab(self):
        f = self.f
        tk.Label(
            self.tab_emp,
            text="Enter each person once. Pay rates are not kept here; enter wages and salaries in "
                 "Pay rates... inside the P&L Labor section.",
            font=(f, 9), fg=STEEL, bg=WHITE, anchor="w",
        ).pack(fill="x", pady=(0, 8))

        # 0.3.24: buttons pinned ABOVE the table so display scaling never hides them
        bar = tk.Frame(self.tab_emp, bg=WHITE)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Button(bar, text="Add Employee", style="Small.TButton",
                   command=self._add_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Edit", style="Small.TButton",
                   command=self._edit_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Toggle Active", style="Small.TButton",
                   command=self._toggle_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Remove", style="Small.TButton",
                   command=self._remove_employee).pack(side="left")

        cols = ("name", "position", "role", "pay_type", "active")
        self.emp_tree = ttk.Treeview(self.tab_emp, columns=cols, show="headings", height=12)
        for cid, txt, w in (("name", "Name", 200), ("position", "Position", 180),
                            ("role", "Role Group", 120), ("pay_type", "Pay Type", 110),
                            ("active", "Active", 80)):
            self.emp_tree.heading(cid, text=txt)
            self.emp_tree.column(cid, width=w, anchor="w")
        self.emp_tree.pack(fill="both", expand=True)

    def _build_schedule_tab(self):
        f = self.f
        bar = tk.Frame(self.tab_sch, bg=WHITE)
        bar.pack(fill="x", pady=(0, 8))

        ttk.Button(bar, text="< Prev", style="Small.TButton",
                   command=lambda: self._step_week(-1)).pack(side="left")
        self.sch_week_lbl = tk.Label(bar, text="", font=(f, 11, "bold"),
                                     fg=CHARCOAL, bg=WHITE, padx=10)
        self.sch_week_lbl.pack(side="left")
        ttk.Button(bar, text="Next >", style="Small.TButton",
                   command=lambda: self._step_week(1)).pack(side="left")

        self.lock_var = tk.BooleanVar(value=False)
        # 0.3.24: takefocus off, so the dotted focus ring does not stay around Lock Week
        self.lock_chk = ttk.Checkbutton(bar, text="Lock Week (Notes Stay Editable)",
                                        variable=self.lock_var, takefocus=False,
                                        command=self._on_lock_toggle)
        self.lock_chk.pack(side="left", padx=(16, 0))

        ttk.Button(bar, text="Print Schedule PDF", style="Small.TButton",
                   command=self._print_schedule_pdf).pack(side="right")

        self.sch_grid_wrap = tk.Frame(self.tab_sch, bg=WHITE)
        self.sch_grid_wrap.pack(fill="both", expand=True)

        # Notes + Save row
        nrow = tk.Frame(self.tab_sch, bg=WHITE, pady=6)
        nrow.pack(fill="x")
        tk.Label(nrow, text="Week notes (always editable):", font=(f, 9),
                 fg=STEEL, bg=WHITE).pack(side="left", padx=(0, 6))
        self.notes_var = tk.StringVar()
        ttk.Entry(nrow, textvariable=self.notes_var, width=52).pack(side="left", fill="x", expand=True)
        ttk.Button(nrow, text="Save Schedule", style="Small.TButton",
                   command=self._save_schedule).pack(side="right", padx=(8, 0))
        # 0.3.24: Repeat Week, right beside Save Schedule
        self.repeat_btn = ttk.Button(nrow, text="Repeat Week", style="Small.TButton",
                                     command=self._repeat_week)
        self.repeat_btn.pack(side="right", padx=(8, 0))

        tk.Label(self.tab_sch, text="Repeat Week copies last week's shifts. "
                                    "Type a shift like 8a-4p or 8-4, hours like 8, or Off.",
                 font=(f, 9), fg=STEEL, bg=WHITE, anchor="w").pack(fill="x")

    # -- Employees actions --
    def _refresh_employees(self):
        for i in self.emp_tree.get_children():
            self.emp_tree.delete(i)
        for emp in self.db.list_pl_employees(active_only=False):
            self.emp_tree.insert("", "end", iid=str(emp["id"]), values=(
                emp["name"], emp["position"], emp["role_group"], emp["pay_type"],
                "Yes" if emp["active"] else "No",
            ))

    def _selected_emp_id(self):
        sel = self.emp_tree.selection()
        return int(sel[0]) if sel else None

    def _add_employee(self):
        EmployeeEditDialog(self, self.app, on_save=self._after_emp_change)

    def _edit_employee(self):
        eid = self._selected_emp_id()
        if eid is None:
            return
        emp = self.db.get_pl_employee(eid)
        if emp:
            EmployeeEditDialog(self, self.app, emp=emp, on_save=self._after_emp_change)

    def _toggle_employee(self):
        eid = self._selected_emp_id()
        if eid is None:
            return
        emp = self.db.get_pl_employee(eid)
        if emp:
            emp["active"] = 0 if emp["active"] else 1
            self.db.save_pl_employee(emp, emp_id=eid)
            self._after_emp_change()

    def _remove_employee(self):
        eid = self._selected_emp_id()
        if eid is None:
            return
        emp = self.db.get_pl_employee(eid)
        if emp and confirm(self, "Remove Employee", f"Remove {emp['name']}?"):
            self.db.delete_pl_employee(eid)
            self._after_emp_change()

    def _after_emp_change(self):
        self._refresh_employees()
        self._load_schedule()
        if self.on_save:
            self.on_save()

    # -- Schedule actions --
    def _step_week(self, delta):
        self._save_schedule(quiet=True)
        self.week_start += datetime.timedelta(days=7 * delta)
        self._load_schedule()

    def _load_schedule(self):
        for w in self.sch_grid_wrap.winfo_children():
            w.destroy()

        f = self.f
        days = pl.week_days(self.week_start)
        day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        self.sch_week_lbl.config(text=pl.format_week_label(self.week_start))

        meta = self.db.get_pl_week_meta(days[0].isoformat())
        locked = bool(meta["schedule_locked"])
        self.lock_var.set(locked)
        self.notes_var.set(meta["schedule_notes"])

        emps = self.db.list_pl_employees(active_only=True)
        shifts = self.db.list_pl_shifts_range(days[0].isoformat(), days[-1].isoformat())
        shift_map = {(s["employee_id"], s["day"]): s for s in shifts}

        grid = tk.Frame(self.sch_grid_wrap, bg=WHITE, bd=1, relief="solid", padx=6, pady=6)
        grid.pack(fill="both", expand=True)

        tk.Label(grid, text="Employee", font=(f, 9, "bold"), fg=CHARCOAL, bg="#E8EDF2",
                 width=18, anchor="w", padx=4, pady=3).grid(row=0, column=0, sticky="ew")
        for i, d in enumerate(days):
            tk.Label(grid, text=f"{day_names[i]}\n{pl.MONTH_SHORT[d.month - 1]} {d.day}",
                     font=(f, 8, "bold"), fg=CHARCOAL, bg="#E8EDF2", width=9, pady=2).grid(
                         row=0, column=i + 1, sticky="ew", padx=1)
        tk.Label(grid, text="Hours", font=(f, 9, "bold"), fg=CHARCOAL, bg="#E8EDF2",
                 width=7, anchor="e", padx=4).grid(row=0, column=8, sticky="ew")

        self.sch_vars = {}
        self.sch_entries = []
        self.emp_tot_lbls = {}
        self.day_tot_lbls = []

        for r_idx, emp in enumerate(emps, 1):
            eid = emp["id"]
            tk.Label(grid, text=emp["name"], font=(f, 9), fg=CHARCOAL, bg=WHITE,
                     anchor="w", padx=4).grid(row=r_idx, column=0, sticky="w", pady=2)
            row_vars = []
            for i, d in enumerate(days):
                sh = shift_map.get((eid, d.isoformat()))
                v = tk.StringVar(value=(sh["shift_text"] if sh else ""))
                v.trace_add("write", lambda *_a: self._recalc_schedule_totals())
                ent = ttk.Entry(grid, textvariable=v, width=9, justify="center",
                                state="disabled" if locked else "normal")
                ent.grid(row=r_idx, column=i + 1, padx=1, pady=2)
                row_vars.append(v)
                self.sch_entries.append(ent)
            self.sch_vars[eid] = row_vars
            tl = tk.Label(grid, text="0", font=(f, 9, "bold"), fg=CHARCOAL, bg=WHITE,
                          width=7, anchor="e", padx=4)
            tl.grid(row=r_idx, column=8, sticky="e")
            self.emp_tot_lbls[eid] = tl

        tot_r = len(emps) + 1
        tk.Label(grid, text="Hours per day", font=(f, 9, "bold"), fg=CHARCOAL, bg="#F0F2F5",
                 anchor="w", padx=4, pady=3).grid(row=tot_r, column=0, sticky="ew", pady=(4, 0))
        for i in range(7):
            dl = tk.Label(grid, text="0", font=(f, 9, "bold"), fg=CHARCOAL, bg="#F0F2F5", pady=3)
            dl.grid(row=tot_r, column=i + 1, sticky="ew", padx=1, pady=(4, 0))
            self.day_tot_lbls.append(dl)
        self.grand_tot_lbl = tk.Label(grid, text="0", font=(f, 9, "bold"), fg=CHARCOAL,
                                      bg="#F0F2F5", anchor="e", padx=4, pady=3)
        self.grand_tot_lbl.grid(row=tot_r, column=8, sticky="ew", pady=(4, 0))

        self._recalc_schedule_totals()
        self._sync_lock_buttons()

    def _sync_lock_buttons(self):
        locked = bool(self.lock_var.get())
        if hasattr(self, "repeat_btn"):
            self.repeat_btn.config(state="disabled" if locked else "normal")

    def _repeat_week(self):
        """0.3.24: copy last week's shifts for every active employee into this week's boxes.
        Nothing is saved until Save Schedule (or Close)."""
        if bool(self.lock_var.get()):
            messagebox.showinfo("Repeat Week", "This week is locked. Unlock it to repeat last week.",
                                parent=self)
            return
        prev_days = pl.week_days(self.week_start - datetime.timedelta(days=7))
        shifts = self.db.list_pl_shifts_range(prev_days[0].isoformat(), prev_days[-1].isoformat())
        prev_map = {(s["employee_id"], s["day"]): s["shift_text"] for s in shifts}
        if not any((txt or "").strip() for txt in prev_map.values()):
            messagebox.showinfo("Repeat Week", "Last week has no shifts to copy yet.", parent=self)
            return
        for eid, row_vars in self.sch_vars.items():
            for i, d in enumerate(prev_days):
                row_vars[i].set(prev_map.get((eid, d.isoformat()), "") or "")
        self._recalc_schedule_totals()

    def _on_lock_toggle(self):
        locked = bool(self.lock_var.get())
        for ent in self.sch_entries:
            ent.config(state="disabled" if locked else "normal")
        self.db.save_pl_week_meta(self.week_start.isoformat(),
                                  food_cost_override=False,
                                  schedule_locked=locked,
                                  schedule_notes=self.notes_var.get())
        self._sync_lock_buttons()
        try:
            self.focus_set()
        except tk.TclError:
            pass

    def _recalc_schedule_totals(self):
        day_tots = [0.0] * 7
        grand = 0.0
        for eid, row_vars in self.sch_vars.items():
            etot = 0.0
            for i, v in enumerate(row_vars):
                try:
                    h = pl.parse_shift_hours(v.get())
                except ValueError:
                    h = 0.0
                etot += h
                day_tots[i] += h
            grand += etot
            self.emp_tot_lbls[eid].config(text=f"{etot:g}")
        for i, dl in enumerate(self.day_tot_lbls):
            dl.config(text=f"{day_tots[i]:g}")
        self.grand_tot_lbl.config(text=f"{grand:g}")

    def _save_schedule(self, quiet=False):
        days = pl.week_days(self.week_start)
        locked = bool(self.lock_var.get())
        if not locked:
            for eid, row_vars in self.sch_vars.items():
                for i, d in enumerate(days):
                    raw = row_vars[i].get().strip()
                    try:
                        hrs = pl.parse_shift_hours(raw)
                    except ValueError as e:
                        if not quiet:
                            messagebox.showerror("Weekly Schedule", str(e), parent=self)
                        return False
                    self.db.save_pl_shift(eid, d.isoformat(), raw, hrs)
        self.db.save_pl_week_meta(days[0].isoformat(),
                                  food_cost_override=False,
                                  schedule_locked=locked,
                                  schedule_notes=self.notes_var.get())
        if self.on_save:
            self.on_save()
        return True

    def _print_schedule_pdf(self):
        self._save_schedule(quiet=True)
        downloads = Path.home() / "Downloads"
        stem = f"Weekly_Schedule_{self.week_start.isoformat()}"
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialdir=str(downloads if downloads.is_dir() else Path.home()),
            initialfile=stem + ".pdf",
        )
        if not path:
            return
        try:
            pl_export.schedule_pdf(self.db, self.week_start, path)
        except OSError as e:
            messagebox.showerror("Print Schedule PDF", f"Could not save PDF: {e}", parent=self)

    def _close(self):
        self._save_schedule(quiet=True)
        self.destroy()


class EmployeeEditDialog(tk.Toplevel):
    """Add or edit one employee (NO pay rates here)."""
    def __init__(self, parent, app, emp=None, on_save=None):
        super().__init__(parent)
        self.app = app
        self.db = app.db
        self.emp = emp
        self.on_save = on_save
        self.title("Edit Employee" if emp else "Add Employee")
        self.configure(bg=BG)
        self.resizable(False, False)

        pad = tk.Frame(self, bg=BG, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        self.name_var = tk.StringVar(value=emp["name"] if emp else "")
        self.pos_var = tk.StringVar(value=emp["position"] if emp else "")
        self.role_var = tk.StringVar(value=emp["role_group"] if emp else "Staff")
        self.type_var = tk.StringVar(value=emp["pay_type"] if emp else "Hourly")
        self.active_var = tk.BooleanVar(value=bool(emp["active"]) if emp else True)

        rows = [
            ("Name:", ttk.Entry(pad, textvariable=self.name_var, width=26)),
            ("Position:", ttk.Entry(pad, textvariable=self.pos_var, width=26)),
            ("Role Group:", ttk.Combobox(pad, textvariable=self.role_var,
                                         values=["Management", "Staff"], state="readonly", width=24)),
            ("Pay Type:", ttk.Combobox(pad, textvariable=self.type_var,
                                       values=["Hourly", "Salaried"], state="readonly", width=24)),
        ]
        for r, (lbl, widget) in enumerate(rows):
            tk.Label(pad, text=lbl, bg=BG, fg=CHARCOAL).grid(row=r, column=0, sticky="e", padx=(0, 8), pady=4)
            widget.grid(row=r, column=1, sticky="w", pady=4)
        ttk.Checkbutton(pad, text="Active", variable=self.active_var).grid(
            row=len(rows), column=1, sticky="w", pady=4)

        btns = tk.Frame(pad, bg=BG)
        btns.grid(row=len(rows) + 1, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self._save).pack(side="right", padx=(0, 6))

        _center_dialog(self, app)
        modal(self, app)

    def _save(self):
        data = {
            "name": self.name_var.get(),
            "position": self.pos_var.get(),
            "role_group": self.role_var.get(),
            "pay_type": self.type_var.get(),
            "pay_rate": self.emp["pay_rate"] if self.emp else 0.0,
            "salary_period": self.emp["salary_period"] if self.emp else "month",
            "active": 1 if self.active_var.get() else 0,
        }
        try:
            self.db.save_pl_employee(data, emp_id=self.emp["id"] if self.emp else None)
        except ValueError as e:
            messagebox.showerror("Employee", str(e), parent=self)
            return
        if self.on_save:
            self.on_save()
        self.destroy()


# ==============================================================================
# Pay Rates... Dialog (opened from inside P&L Labor section)
# ==============================================================================

class PayRatesDialog(tk.Toplevel):
    def __init__(self, parent, app, week_start, on_save=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.f = app.family
        self.on_save = on_save
        self.week_start, self.week_end = pl.week_bounds(week_start)

        self.title("Pay Rates")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._build_ui()
        _center_dialog(self, app)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        cur = (self.db.currency() or "$") or "$"
        pad = tk.Frame(self, bg=BG, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        tk.Label(pad, text="Pay Rates", font=(f, 15, "bold"), fg=CHARCOAL, bg=BG).pack(anchor="w")
        tk.Label(pad, text="Wages and salaries for each person, plus Payroll Taxes & Benefits %. "
                           "Hours come from the Weekly Schedule.",
                 font=(f, 9), fg=STEEL, bg=BG).pack(anchor="w", pady=(0, 8))

        emps = self.db.list_pl_employees(active_only=True)
        shifts = self.db.list_pl_shifts_range(self.week_start.isoformat(), self.week_end.isoformat())
        hrs_map = {}
        for sh in shifts:
            hrs_map[sh["employee_id"]] = hrs_map.get(sh["employee_id"], 0.0) + float(sh["hours"] or 0.0)

        tbl = tk.Frame(pad, bg=WHITE, bd=1, relief="solid", padx=8, pady=6)
        tbl.pack(fill="x", pady=(0, 8))

        for c, (txt, w, anc) in enumerate((
            ("Employee", 18, "w"), ("Position", 15, "w"), ("Pay Type", 10, "w"),
            (f"Pay ({cur})", 12, "e"), ("Period", 10, "w"), ("Hrs (wk)", 8, "e")
        )):
            tk.Label(tbl, text=txt, font=(f, 9, "bold"), fg=CHARCOAL, bg="#E8EDF2",
                     width=w, anchor=anc, padx=4, pady=3).grid(row=0, column=c, sticky="ew")

        self.rate_vars = {}
        self.period_vars = {}
        for r, emp in enumerate(emps, 1):
            eid = emp["id"]
            tk.Label(tbl, text=emp["name"], font=(f, 10), fg=CHARCOAL, bg=WHITE,
                     anchor="w", padx=4).grid(row=r, column=0, sticky="w", pady=3)
            tk.Label(tbl, text=emp["position"], font=(f, 9), fg=STEEL, bg=WHITE,
                     anchor="w", padx=4).grid(row=r, column=1, sticky="w", pady=3)
            tk.Label(tbl, text=emp["pay_type"], font=(f, 9), fg=CHARCOAL, bg=WHITE,
                     anchor="w", padx=4).grid(row=r, column=2, sticky="w", pady=3)

            rv = tk.StringVar(value=money_text(emp["pay_rate"], cur))
            rate_ent = ttk.Entry(tbl, textvariable=rv, width=11, justify="right")
            rate_ent.grid(row=r, column=3, padx=4, pady=3)
            _bind_select_all_on_focus(rate_ent)
            self.rate_vars[eid] = rv

            if emp["pay_type"] == "Salaried":
                pv = tk.StringVar(value=emp.get("salary_period") or "month")
                ttk.Combobox(tbl, textvariable=pv, values=["month", "year"],
                             state="readonly", width=8).grid(row=r, column=4, padx=4, pady=3)
                self.period_vars[eid] = pv
            else:
                tk.Label(tbl, text="per hour", font=(f, 9), fg=STEEL, bg=WHITE).grid(
                    row=r, column=4, padx=4, pady=3)
                self.period_vars[eid] = None

            hrs = hrs_map.get(eid, 0.0)
            tk.Label(tbl, text=f"{hrs:g}", font=(f, 10), fg=CHARCOAL, bg=WHITE,
                     anchor="e", padx=4).grid(row=r, column=5, sticky="e", pady=3)

        # Benefits %
        brow = tk.Frame(pad, bg=BG)
        brow.pack(fill="x", pady=(2, 8))
        tk.Label(brow, text="Payroll Taxes & Benefits %:", font=(f, 10, "bold"),
                 fg=CHARCOAL, bg=BG).pack(side="left")
        self.ben_var = tk.StringVar(value=f"{self.db.get_pl_benefits_pct():g}")
        ttk.Entry(brow, textvariable=self.ben_var, width=8, justify="right").pack(side="left", padx=(8, 6))
        tk.Label(brow, text="% of management + staff payroll", font=(f, 9),
                 fg=STEEL, bg=BG).pack(side="left")

        # Show the math box
        mbox = tk.Frame(pad, bg=MATH_BG, highlightbackground=MATH_BORDER,
                        highlightthickness=1, padx=10, pady=8)
        mbox.pack(fill="x", pady=(0, 10))
        self.math_lbl = tk.Label(
            mbox, text=pl.format_pay_math(self.db, self.week_start, cur),
            font=(f, 9), fg=CHARCOAL, bg=MATH_BG, justify="left", anchor="w", wraplength=660,
        )
        self.math_lbl.pack(fill="x")

        btns = tk.Frame(pad, bg=BG)
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self._save).pack(side="right", padx=(0, 8))

    def _save(self):
        try:
            for eid, rv in self.rate_vars.items():
                rate = _parse_money_zero(rv.get())
                pv = self.period_vars[eid]
                period = pv.get() if pv is not None else "month"
                self.db.set_pl_employee_pay(eid, rate, period)
            ben = _parse_money_zero(self.ben_var.get())
            self.db.set_pl_benefits_pct(ben)
        except ValueError as e:
            messagebox.showerror("Pay Rates", str(e), parent=self)
            return
        if self.on_save:
            self.on_save()
        self.destroy()


# ==============================================================================
# Targets & FY... Dialog
# ==============================================================================

class TargetsFYDialog(tk.Toplevel):
    def __init__(self, parent, app, on_save=None):
        super().__init__(app)
        self.app = app
        self.db = app.db
        self.f = app.family
        self.on_save = on_save

        self.title("Targets & Fiscal Year")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._build_ui()
        _center_dialog(self, app)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        targets = self.db.get_pl_targets()
        fy_m = self.db.get_pl_fy_start_month()

        pad = tk.Frame(self, bg=BG, padx=18, pady=14)
        pad.pack(fill="both", expand=True)

        tk.Label(pad, text="Targets & Fiscal Year", font=(f, 15, "bold"),
                 fg=CHARCOAL, bg=BG).pack(anchor="w")
        tk.Label(pad, text="Set your kitchen's own targets. A % turns yellow above 'OK up to', "
                           "and red above 'Red above'.",
                 font=(f, 9), fg=STEEL, bg=BG).pack(anchor="w", pady=(2, 10))

        grid = tk.Frame(pad, bg=BG)
        grid.pack(fill="x", pady=(0, 12))
        tk.Label(grid, text="OK up to (%)", font=(f, 10, "bold"), fg=CHARCOAL, bg=BG).grid(
            row=0, column=1, padx=8, pady=(0, 4))
        tk.Label(grid, text="Red above (%)", font=(f, 10, "bold"), fg=CHARCOAL, bg=BG).grid(
            row=0, column=2, padx=8, pady=(0, 4))

        self.t_vars = {}
        rows = [
            ("food", "Food cost %"),
            ("bev", "Beverage cost %"),
            ("labor", "Labor %"),
            ("prime", "Prime cost %"),
        ]
        for r, (prefix, label) in enumerate(rows, 1):
            tk.Label(grid, text=label, font=(f, 10), fg=CHARCOAL, bg=BG,
                     width=18, anchor="w").grid(row=r, column=0, sticky="w", pady=4)
            wv = tk.StringVar(value=f"{targets[prefix + '_warn']:g}")
            rv = tk.StringVar(value=f"{targets[prefix + '_red']:g}")
            ttk.Entry(grid, textvariable=wv, width=10, justify="right").grid(row=r, column=1, padx=8, pady=4)
            ttk.Entry(grid, textvariable=rv, width=10, justify="right").grid(row=r, column=2, padx=8, pady=4)
            self.t_vars[prefix + "_warn"] = wv
            self.t_vars[prefix + "_red"] = rv

        # Fiscal Year starts picker
        fbox = tk.LabelFrame(pad, text="  Fiscal Year  ", font=(f, 10, "bold"),
                             fg=CHARCOAL, bg=BG, padx=10, pady=8)
        fbox.pack(fill="x", pady=(0, 12))

        frow = tk.Frame(fbox, bg=BG)
        frow.pack(fill="x")
        tk.Label(frow, text="Fiscal Year starts:", font=(f, 10), fg=CHARCOAL, bg=BG).pack(side="left")
        self.fy_var = tk.StringVar(value=pl.MONTH_NAMES[fy_m - 1])
        cb = ttk.Combobox(frow, textvariable=self.fy_var, values=pl.MONTH_NAMES,
                          state="readonly", width=14)
        cb.pack(side="left", padx=(8, 0))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._update_fy_preview())

        self.fy_preview = tk.Label(fbox, text="", font=(f, 9), fg=STEEL, bg=BG,
                                   anchor="w", justify="left", wraplength=420)
        self.fy_preview.pack(fill="x", pady=(6, 0))
        self._update_fy_preview()

        btns = tk.Frame(pad, bg=BG)
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self._save).pack(side="right", padx=(0, 8))

    def _update_fy_preview(self):
        m = pl.MONTH_NAMES.index(self.fy_var.get()) + 1
        today = datetime.date.today()
        fy = pl.fiscal_year_for_month(today.year, m, m)
        yr_lbl = pl.format_year_label(fy, m)
        q1 = pl.format_quarter_label(fy, 1, m)
        q4 = pl.format_quarter_label(fy, 4, m)
        self.fy_preview.config(text=f"Example: {yr_lbl}   |   {q1} ... {q4}")

    def _save(self):
        try:
            vals = {k: parse_number(v.get()) for k, v in self.t_vars.items()}
            self.db.set_pl_targets(vals)
            m = pl.MONTH_NAMES.index(self.fy_var.get()) + 1
            self.db.set_pl_fy_start_month(m)
        except ValueError as e:
            messagebox.showerror("Targets & Fiscal Year", str(e), parent=self)
            return
        if self.on_save:
            self.on_save()
        self.destroy()
