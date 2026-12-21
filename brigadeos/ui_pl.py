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

        ttk.Button(top, text="< Home", command=self._go_home,
                   style="Small.TButton").pack(side="left")
        tk.Label(top, text="Prime Cost & P&L", font=(f, 18, "bold"),
                 fg=CHARCOAL, bg=BG).pack(side="left", padx=(14, 20))

        # Period buttons: Week | Month | Quarter | Year
        pbox = tk.Frame(top, bg=BG)
        pbox.pack(side="left")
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
        nav.pack(side="left", padx=(16, 0))
        ttk.Button(nav, text="< Prev", command=lambda: self.step_period(-1),
                   style="Small.TButton").pack(side="left")
        self.period_lbl = tk.Label(nav, text="", font=(f, 12, "bold"),
                                   fg=CHARCOAL, bg=BG, padx=10)
        self.period_lbl.pack(side="left")
        ttk.Button(nav, text="Next >", command=lambda: self.step_period(1),
                   style="Small.TButton").pack(side="left")

        # Action bar
        act = tk.Frame(self, bg=BG)
        act.pack(fill="x", padx=18, pady=(4, 8))

        ttk.Button(act, text="Enter Sales & Invoices...",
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
# Enter Sales & Invoices... Dialog (Sun-Sat grid + Month Inv + Week override)
# ==============================================================================

class SalesInvoicesDialog(tk.Toplevel):
    ROWS = [
        ("food_sales", "Food Sales"),
        ("bev_sales", "Beverage Sales"),
        ("direct_food_invoices", "Direct Food Invoices"),
        ("bev_invoices", "Beverage Invoices"),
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

        self.title("Enter Sales & Invoices")
        self.configure(bg=BG)
        self.resizable(False, False)

        self._build_ui()
        self._load_week()
        self._load_month_meta()
        _center_dialog(self, app)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        pad = tk.Frame(self, bg=BG, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        # Header + Week navigation
        top = tk.Frame(pad, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top, text="Enter Sales & Invoices (Sun - Sat)",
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

        # Sun-Sat Grid
        grid = tk.Frame(pad, bg=WHITE, bd=1, relief="solid", padx=8, pady=8)
        grid.pack(fill="x", pady=(0, 10))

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
                row_vars.append(v)
            self.vars[field] = row_vars
            tl = tk.Label(grid, text="0.00", font=(f, 10, "bold"), fg=CHARCOAL, bg=WHITE,
                          width=12, anchor="e")
            tl.grid(row=r_idx, column=8, padx=4, pady=3, sticky="e")
            self.tot_lbls[field] = tl

        # Week food cost manual override
        wbox = tk.LabelFrame(pad, text="  Week Food Cost Override (optional)  ",
                             font=(f, 10, "bold"), fg=CHARCOAL, bg=BG, padx=10, pady=6)
        wbox.pack(fill="x", pady=(0, 8))
        tk.Label(wbox, text="Leave blank to use Daily Pull Sheet pulls + Direct Food Invoices. "
                            "Or type a manual week food cost:",
                 font=(f, 9), fg=STEEL, bg=BG).pack(side="left", padx=(0, 8))
        self.override_var = tk.StringVar()
        ttk.Entry(wbox, textvariable=self.override_var, width=12, justify="right").pack(side="left")

        # Month Inventory & Staff/Comp Meals
        mbox = tk.LabelFrame(
            pad, text=f"  Month Inventory & Deductions ({pl.format_month_full_label(self.year, self.month)})  ",
            font=(f, 10, "bold"), fg=CHARCOAL, bg=BG, padx=10, pady=8,
        )
        mbox.pack(fill="x", pady=(0, 10))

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
            ttk.Entry(mbox, textvariable=self.m_vars[key], width=11, justify="right").grid(
                row=r, column=c + 1, sticky="w", padx=(0, 10), pady=3)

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

        # Bottom buttons
        btns = tk.Frame(pad, bg=BG)
        btns.pack(fill="x")
        ttk.Button(btns, text="Close", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self._save).pack(side="right", padx=(0, 8))

    def _step_week(self, delta):
        self._save_week_silent()
        self.week_start += datetime.timedelta(days=7 * delta)
        self._load_week()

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
        days = pl.week_days(self.week_start)
        for i, d in enumerate(days):
            vals = {}
            for field, _ in self.ROWS:
                vals[field] = _parse_money_zero(self.vars[field][i].get())
            self.db.save_pl_daily_sale(d.isoformat(), **vals)
        ov = _parse_money_opt(self.override_var.get())
        self.db.save_pl_week_meta(days[0].isoformat(), food_cost_override=ov)

    def _save(self):
        try:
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
        except ValueError as e:
            messagebox.showerror("Enter Sales & Invoices", f"Check your numbers: {e}", parent=self)
            return
        if self.on_save:
            self.on_save()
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
        self.geometry("880x540")

        self._build_ui()
        self._refresh_employees()
        self._load_schedule()
        _center_dialog(self, app, 880, 540)
        modal(self, app)

    def _build_ui(self):
        f = self.f
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=16, pady=(10, 4))
        tk.Label(top, text="Labor & Schedule", font=(f, 15, "bold"),
                 fg=CHARCOAL, bg=BG).pack(side="left")
        tk.Label(top, text="Hours only - no wages or salaries shown here",
                 font=(f, 9), fg=STEEL, bg=BG).pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        self.tab_emp = tk.Frame(self.nb, bg=WHITE, padx=12, pady=10)
        self.tab_sch = tk.Frame(self.nb, bg=WHITE, padx=12, pady=10)
        self.nb.add(self.tab_emp, text="  Employees  ")
        self.nb.add(self.tab_sch, text="  Weekly Schedule  ")

        self._build_employees_tab()
        self._build_schedule_tab()

        bot = tk.Frame(self, bg=BG)
        bot.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Button(bot, text="Close", command=self._close).pack(side="right")

    def _build_employees_tab(self):
        f = self.f
        tk.Label(
            self.tab_emp,
            text="Enter each person once. Pay rates are not kept here; enter wages and salaries in "
                 "Pay rates... inside the P&L Labor section.",
            font=(f, 9), fg=STEEL, bg=WHITE, anchor="w",
        ).pack(fill="x", pady=(0, 8))

        cols = ("name", "position", "role", "pay_type", "active")
        self.emp_tree = ttk.Treeview(self.tab_emp, columns=cols, show="headings", height=12)
        for cid, txt, w in (("name", "Name", 200), ("position", "Position", 180),
                            ("role", "Role Group", 120), ("pay_type", "Pay Type", 110),
                            ("active", "Active", 80)):
            self.emp_tree.heading(cid, text=txt)
            self.emp_tree.column(cid, width=w, anchor="w")
        self.emp_tree.pack(fill="both", expand=True)

        bar = tk.Frame(self.tab_emp, bg=WHITE, pady=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Add Employee", style="Small.TButton",
                   command=self._add_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Edit", style="Small.TButton",
                   command=self._edit_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Toggle Active", style="Small.TButton",
                   command=self._toggle_employee).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="Remove", style="Small.TButton",
                   command=self._remove_employee).pack(side="left")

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
        ttk.Checkbutton(bar, text="Lock Week (Notes Stay Editable)",
                        variable=self.lock_var,
                        command=self._on_lock_toggle).pack(side="left", padx=(16, 0))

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

        tk.Label(self.tab_sch, text="Type a shift like 8a-4p, hours like 8 or 7.5, or Off. "
                                    "Week runs Sunday to Saturday.",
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

    def _on_lock_toggle(self):
        locked = bool(self.lock_var.get())
        for ent in self.sch_entries:
            ent.config(state="disabled" if locked else "normal")
        self.db.save_pl_week_meta(self.week_start.isoformat(),
                                  food_cost_override=False,
                                  schedule_locked=locked,
                                  schedule_notes=self.notes_var.get())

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
            ttk.Entry(tbl, textvariable=rv, width=11, justify="right").grid(row=r, column=3, padx=4, pady=3)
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
