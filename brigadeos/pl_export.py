# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.23: PDF and Excel (.xlsx) exports for Prime Cost & P&L and Weekly Schedule."""
import datetime
from xml.sax.saxutils import escape as _xml_esc
import zipfile

from . import pdf as _pdf
from . import pl, rules

_CHARCOAL = (0.17, 0.18, 0.20)
_STEEL = (0.48, 0.53, 0.58)
_RULE = (0.82, 0.85, 0.88)
_SEC_BG = (0.89, 0.92, 0.95)
_PRIME_BG = (1.00, 0.95, 0.77)
_PRIME_BORDER = (0.90, 0.78, 0.43)
_WARN_COLOR = (0.90, 0.65, 0.00)
_RED_COLOR = (0.78, 0.16, 0.16)
_ZEBRA = (0.96, 0.97, 0.98)


def _money(cur, v):
    return rules.format_money(v, cur)


def _pct(v):
    return pl.fmt_pct(v)


def _draw_dot(doc, cx, cy, r, color):
    """Draw a small filled circle in PDF using 4 Bezier curves."""
    k = r * 0.55228475
    ops = [
        b"%.3f %.3f %.3f rg" % color,
        b"%.2f %.2f m" % (cx + r, cy),
        b"%.2f %.2f %.2f %.2f %.2f %.2f c" % (cx + r, cy + k, cx + k, cy + r, cx, cy + r),
        b"%.2f %.2f %.2f %.2f %.2f %.2f c" % (cx - k, cy + r, cx - r, cy + k, cx - r, cy),
        b"%.2f %.2f %.2f %.2f %.2f %.2f c" % (cx - r, cy - k, cx - k, cy - r, cx, cy - r),
        b"%.2f %.2f %.2f %.2f %.2f %.2f c f" % (cx + k, cy - r, cx + r, cy - k, cx + r, cy),
    ]
    doc.ops.extend(ops)


def _flag_color(flag):
    if flag == "red":
        return _RED_COLOR
    if flag == "warn":
        return _WARN_COLOR
    return None


def _draw_pl_header(doc, db, report):
    W = doc.size[0]
    M = _pdf.MARGIN
    name = db.restaurant_name()
    if name:
        doc.text(M, doc.y, name, 11, color=_STEEL)
        doc.y -= 18
    doc.text(M, doc.y, f"Prime Cost & P&L - {report['period_label']}", 17, bold=True, color=_CHARCOAL)
    doc.y -= 15
    doc.text(M, doc.y, report["date_range_label"], 9.5, color=_STEEL)
    doc.y -= 8
    doc.line(M, doc.y, W - M, doc.y, color=_CHARCOAL, width=1.1)
    doc.y -= 16


def _add_page_footers(doc, has_flags=False):
    M = _pdf.MARGIN
    W = doc.size[0]
    today_s = datetime.date.today().strftime("%B %d, %Y").replace(" 0", " ")
    total_pages = len(doc.pages)
    for idx, ops in enumerate(doc.pages, 1):
        doc.ops = ops
        fy = 26
        doc.line(M, fy + 10, W - M, fy + 10, color=_RULE, width=0.5)
        doc.text(M, fy, f"Printed on {today_s}", 8, color=_STEEL)
        if has_flags:
            cx = W / 2 - 58
            _draw_dot(doc, cx, fy + 2.8, 3.0, _WARN_COLOR)
            _draw_dot(doc, cx + 9, fy + 2.8, 3.0, _RED_COLOR)
            doc.text(cx + 16, fy, "Outside your kitchen's target", 8, color=_STEEL)
        doc.text(W - M, fy, f"Page {idx} of {total_pages}", 8, color=_STEEL, align="right")


def pl_pdf(db, report, path, size=None):
    """Export expanded Prime Cost & P&L report to PDF.
    - All sections expanded.
    - Labor totals only (NO individual pay rates).
    - Color dots kept for out-of-tolerance targets.
    - Year view includes Q1-Q4 Quarterly Breakdown.
    - Ends with Prepared by + Signature line.
    """
    doc = _pdf.PDF(size or db.page_size())
    W = doc.size[0]
    M = _pdf.MARGIN
    cur = db.currency() or "$"

    col_amt = W - M - 76
    col_pct = W - M - 16
    col_dot = W - M - 5

    _draw_pl_header(doc, db, report)

    def ensure(h):
        if doc.y - h < M + 28:
            doc.new_page()
            _draw_pl_header(doc, db, report)

    def section_bar(title):
        ensure(22)
        doc.rect(M, doc.y - 4, W - 2 * M, 16, _SEC_BG)
        doc.text(M + 6, doc.y, title.upper(), 9.5, bold=True, color=_CHARCOAL)
        doc.text(col_amt, doc.y, cur, 9, bold=True, color=_STEEL, align="right")
        doc.text(col_pct, doc.y, "%", 9, bold=True, color=_STEEL, align="right")
        doc.y -= 18

    def row(label, amt, pct=None, indent=12, bold=False, flag=None, rule_above=False):
        ensure(16)
        if rule_above:
            doc.line(col_amt - 70, doc.y + 10, col_pct, doc.y + 10, color=_CHARCOAL, width=0.6)
        doc.text(M + indent, doc.y, _pdf._fit(label, 9.5, col_amt - M - indent - 75, bold=bold),
                 9.5, bold=bold, color=_CHARCOAL)
        doc.text(col_amt, doc.y, _money(cur, amt), 9.5, bold=bold, color=_CHARCOAL, align="right")
        if pct is not None:
            doc.text(col_pct, doc.y, _pct(pct), 9.5, bold=bold, color=_CHARCOAL, align="right")
        fc = _flag_color(flag)
        if fc:
            _draw_dot(doc, col_dot, doc.y + 3.0, 3.3, fc)
        doc.y -= 14

    def summary_row(label, amt, pct=None, flag=None):
        ensure(20)
        doc.line(M, doc.y + 11, W - M, doc.y + 11, color=_RULE, width=0.7)
        doc.text(M + 6, doc.y, label, 10, bold=True, color=_CHARCOAL)
        doc.text(col_amt, doc.y, _money(cur, amt), 10, bold=True, color=_CHARCOAL, align="right")
        if pct is not None:
            doc.text(col_pct, doc.y, _pct(pct), 10, bold=True, color=_CHARCOAL, align="right")
        fc = _flag_color(flag)
        if fc:
            _draw_dot(doc, col_dot, doc.y + 3.2, 3.5, fc)
        doc.y -= 18

    fl = report["flags"]
    has_flags = any(fl.values())

    # 1. Sales
    s = report["sales"]
    section_bar("Sales")
    row("Food Sales", s["food"], s["food_pct"])
    row("Beverage Sales", s["bev"], s["bev_pct"])
    row("Total Sales", s["total"], s["total_pct"], bold=True, rule_above=True)
    doc.y -= 4

    # 2. Cost of Sales
    c = report["cost_of_sales"]
    section_bar("Cost of Sales")
    row("Food Cost", c["food"], c["food_pct"], flag=fl["food_cost"])
    row("Beverage Cost", c["bev"], c["bev_pct"], flag=fl["bev_cost"])
    row("Total Cost of Sales", c["total"], c["total_pct"], bold=True, rule_above=True)
    if c.get("note"):
        ensure(14)
        doc.text(M + 12, doc.y, _pdf._fit(c["note"], 8, W - 2 * M - 24), 8, color=_STEEL)
        doc.y -= 13

    # 3. Gross Profit
    gp = report["gross_profit"]
    summary_row("Gross Profit", gp["total"], gp["pct"])

    # 4. Labor (totals only - NEVER individual pay rates)
    lb = report["labor"]
    section_bar("Labor")
    row("Management", lb["management"], lb["management_pct"])
    row("Staff / Hourly", lb["staff"], lb["staff_pct"])
    row(f"Payroll Taxes & Benefits ({lb['benefits_pct_rate']:g}%)", lb["benefits"], lb["benefits_pct"])
    row("Total Labor", lb["total"], lb["total_pct"], bold=True, flag=fl["labor"], rule_above=True)
    doc.y -= 4

    # 5. PRIME COST highlighted bar
    pc = report["prime_cost"]
    ensure(26)
    doc.rect(M, doc.y - 5, W - 2 * M, 20, _PRIME_BG)
    _pdf._box(doc, M, doc.y - 5, W - 2 * M, 20, color=_PRIME_BORDER, width=0.9)
    doc.text(M + 8, doc.y + 1, "PRIME COST", 10.5, bold=True, color=_CHARCOAL)
    doc.text(M + 90, doc.y + 1, "Cost of sales + labor", 8.5, color=_STEEL)
    doc.text(col_amt, doc.y + 1, _money(cur, pc["total"]), 10.5, bold=True, color=_CHARCOAL, align="right")
    doc.text(col_pct, doc.y + 1, _pct(pc["pct"]), 10.5, bold=True, color=_CHARCOAL, align="right")
    fc = _flag_color(fl["prime_cost"])
    if fc:
        _draw_dot(doc, col_dot, doc.y + 4.2, 3.6, fc)
    doc.y -= 24

    # 6. Other Controllable Expenses
    oc = report["other_controllable"]
    if oc["groups"]:
        section_bar("Other Controllable Expenses")
        for g in oc["groups"]:
            ensure(16)
            doc.text(M + 10, doc.y, g["name"], 9.5, bold=True, color=_CHARCOAL)
            doc.y -= 13
            for ln in g["lines"]:
                row(ln["name"], ln["amount"], ln["pct"], indent=22)
            row(f"Total {g['name']}", g["total"], g["pct"], indent=14, bold=True, rule_above=True)
        row("Total Other Controllable Expenses", oc["total"], oc["pct"], indent=8, bold=True, rule_above=True)
        doc.y -= 4

    # 7. Controllable Income
    ci = report["controllable_income"]
    summary_row("Controllable Income", ci["total"], ci["pct"])

    # 8. Non-Controllable Expenses
    nc = report["non_controllable"]
    if nc["groups"]:
        section_bar("Non-Controllable Expenses")
        for g in nc["groups"]:
            ensure(16)
            doc.text(M + 10, doc.y, g["name"], 9.5, bold=True, color=_CHARCOAL)
            doc.y -= 13
            for ln in g["lines"]:
                row(ln["name"], ln["amount"], ln["pct"], indent=22)
            row(f"Total {g['name']}", g["total"], g["pct"], indent=14, bold=True, rule_above=True)
        row("Total Non-Controllable Expenses", nc["total"], nc["pct"], indent=8, bold=True, rule_above=True)
        doc.y -= 4

    # 9. Operating Income & Net Profit
    oi = report["operating_income"]
    np = report["net_profit"]
    summary_row("Operating Income", oi["total"], oi["pct"])
    ensure(24)
    doc.rect(M, doc.y - 5, W - 2 * M, 19, _SEC_BG)
    doc.text(M + 8, doc.y + 1, "NET PROFIT", 10.5, bold=True, color=_CHARCOAL)
    doc.text(col_amt, doc.y + 1, _money(cur, np["total"]), 10.5, bold=True, color=_CHARCOAL, align="right")
    doc.text(col_pct, doc.y + 1, _pct(np["pct"]), 10.5, bold=True, color=_CHARCOAL, align="right")
    doc.y -= 26

    # 10. Quarterly Breakdown (Year view)
    if report["period_type"] == "year" and report.get("quarters"):
        ensure(120)
        section_bar("Quarterly Breakdown (Q1 - Q4)")
        q_cols = [
            (M + 8, "Quarter", "left"),
            (M + 220, "Sales", "right"),
            (M + 290, "Food %", "right"),
            (M + 355, "Labor %", "right"),
            (M + 425, "Prime %", "right"),
            (W - M - 8, "Net Profit", "right"),
        ]
        for x, hdr, al in q_cols:
            doc.text(x, doc.y, hdr, 8.5, bold=True, color=_STEEL, align=al)
        doc.y -= 13
        doc.line(M, doc.y + 9, W - M, doc.y + 9, color=_RULE, width=0.6)
        for idx, q in enumerate(report["quarters"]):
            ensure(16)
            if idx % 2 == 1:
                doc.rect(M, doc.y - 3, W - 2 * M, 14, _ZEBRA)
            doc.text(q_cols[0][0], doc.y, _pdf._fit(q["label"], 8.5, 140), 8.5, color=_CHARCOAL)
            doc.text(q_cols[1][0], doc.y, _money(cur, q["sales"]), 8.5, color=_CHARCOAL, align="right")
            doc.text(q_cols[2][0], doc.y, _pct(q["food_cost_pct"]), 8.5, color=_CHARCOAL, align="right")
            if _flag_color(q["food_flag"]):
                _draw_dot(doc, q_cols[2][0] + 6, doc.y + 2.8, 2.5, _flag_color(q["food_flag"]))
                has_flags = True
            doc.text(q_cols[3][0], doc.y, _pct(q["labor_pct"]), 8.5, color=_CHARCOAL, align="right")
            if _flag_color(q["labor_flag"]):
                _draw_dot(doc, q_cols[3][0] + 6, doc.y + 2.8, 2.5, _flag_color(q["labor_flag"]))
                has_flags = True
            doc.text(q_cols[4][0], doc.y, _pct(q["prime_cost_pct"]), 8.5, color=_CHARCOAL, align="right")
            if _flag_color(q["prime_flag"]):
                _draw_dot(doc, q_cols[4][0] + 6, doc.y + 2.8, 2.5, _flag_color(q["prime_flag"]))
                has_flags = True
            doc.text(q_cols[5][0], doc.y, _money(cur, q["net_profit"]), 8.5, color=_CHARCOAL, align="right")
            doc.y -= 14
        # FY Total row
        ensure(18)
        doc.line(M, doc.y + 10, W - M, doc.y + 10, color=_CHARCOAL, width=0.8)
        doc.text(q_cols[0][0], doc.y, "Fiscal Year Total", 9, bold=True, color=_CHARCOAL)
        doc.text(q_cols[1][0], doc.y, _money(cur, s["total"]), 9, bold=True, color=_CHARCOAL, align="right")
        doc.text(q_cols[2][0], doc.y, _pct(c["food_pct"]), 9, bold=True, color=_CHARCOAL, align="right")
        doc.text(q_cols[3][0], doc.y, _pct(lb["total_pct"]), 9, bold=True, color=_CHARCOAL, align="right")
        doc.text(q_cols[4][0], doc.y, _pct(pc["pct"]), 9, bold=True, color=_CHARCOAL, align="right")
        doc.text(q_cols[5][0], doc.y, _money(cur, np["total"]), 9, bold=True, color=_CHARCOAL, align="right")
        doc.y -= 22

    # 11. Prepared by + Signature block
    ensure(46)
    doc.y -= 8
    doc.line(M, doc.y + 12, W - M, doc.y + 12, color=_RULE, width=0.6)
    doc.text(M, doc.y, "Prepared by:", 9.5, bold=True, color=_CHARCOAL)
    doc.line(M + 68, doc.y - 1, M + 215, doc.y - 1, color=_CHARCOAL, width=0.7)
    doc.text(M + 230, doc.y, "Signature:", 9.5, bold=True, color=_CHARCOAL)
    doc.line(M + 286, doc.y - 1, W - M - 88, doc.y - 1, color=_CHARCOAL, width=0.7)
    doc.text(W - M - 78, doc.y, "Date:", 9.5, bold=True, color=_CHARCOAL)
    doc.line(W - M - 50, doc.y - 1, W - M, doc.y - 1, color=_CHARCOAL, width=0.7)

    _add_page_footers(doc, has_flags=has_flags)
    doc.save(path)


def schedule_pdf(db, week_start, path, size=None):
    """Export Landscape Weekly Schedule PDF (NO wages, NO pay rates, NO dollar signs)."""
    doc = _pdf.PDF(size or db.page_size())
    # Landscape orientation
    doc.size = (doc.size[1], doc.size[0])
    doc.y = doc.size[1] - _pdf.MARGIN

    W = doc.size[0]
    M = _pdf.MARGIN
    sun, sat = pl.week_bounds(week_start)
    days = pl.week_days(sun)
    employees = db.list_pl_employees(active_only=True)
    shifts = db.list_pl_shifts_range(sun.isoformat(), sat.isoformat())
    shift_map = {(s["employee_id"], s["day"]): s for s in shifts}
    meta = db.get_pl_week_meta(sun.isoformat())

    name = db.restaurant_name()
    if name:
        doc.text(M, doc.y, name, 11, color=_STEEL)
        doc.y -= 17
    doc.text(M, doc.y, f"Weekly Kitchen Schedule - {pl.format_week_label(sun)}", 16, bold=True, color=_CHARCOAL)
    doc.y -= 15
    status_txt = "Locked" if meta["schedule_locked"] else "Open"
    doc.text(M, doc.y, f"Hours only (no wages)   |   Week runs Sunday to Saturday   |   Status: {status_txt}",
             9, color=_STEEL)
    doc.y -= 8
    doc.line(M, doc.y, W - M, doc.y, color=_CHARCOAL, width=1.1)
    doc.y -= 18

    # Column layout
    name_w = 130
    pos_w = 95
    tot_w = 54
    day_w = (W - 2 * M - name_w - pos_w - tot_w) / 7.0
    day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

    # Header row
    doc.rect(M, doc.y - 6, W - 2 * M, 24, _SEC_BG)
    doc.text(M + 6, doc.y + 4, "Employee", 9, bold=True, color=_CHARCOAL)
    doc.text(M + name_w + 4, doc.y + 4, "Position", 9, bold=True, color=_CHARCOAL)
    for i, d in enumerate(days):
        cx = M + name_w + pos_w + i * day_w + day_w / 2
        doc.text(cx, doc.y + 7, day_names[i], 9, bold=True, color=_CHARCOAL, align="center")
        doc.text(cx, doc.y - 3, f"{pl.MONTH_SHORT[d.month - 1]} {d.day}", 7.5, color=_STEEL, align="center")
    doc.text(W - M - 6, doc.y + 4, "Hours", 9, bold=True, color=_CHARCOAL, align="right")
    doc.y -= 26

    day_totals = [0.0] * 7
    grand_total = 0.0

    for idx, emp in enumerate(employees):
        if doc.y < M + 60:
            doc.new_page()
            doc.y = doc.size[1] - M
        if idx % 2 == 1:
            doc.rect(M, doc.y - 5, W - 2 * M, 20, _ZEBRA)
        doc.text(M + 6, doc.y + 2, _pdf._fit(emp["name"], 9, name_w - 10), 9, bold=True, color=_CHARCOAL)
        doc.text(M + name_w + 4, doc.y + 2, _pdf._fit(emp["position"], 8.5, pos_w - 8), 8.5, color=_STEEL)
        emp_tot = 0.0
        for i, d in enumerate(days):
            sh = shift_map.get((emp["id"], d.isoformat()))
            stxt = (sh["shift_text"] if sh and sh["shift_text"] else "Off")
            hrs = float(sh["hours"]) if sh else 0.0
            emp_tot += hrs
            day_totals[i] += hrs
            cx = M + name_w + pos_w + i * day_w + day_w / 2
            doc.text(cx, doc.y + 3, _pdf._fit(stxt, 8.5, day_w - 6), 8.5,
                     color=_CHARCOAL if hrs > 0 else _STEEL, align="center")
            if hrs > 0:
                doc.text(cx, doc.y - 5, f"{hrs:g} h", 7, color=_STEEL, align="center")
        grand_total += emp_tot
        doc.text(W - M - 6, doc.y + 2, f"{emp_tot:g}", 9, bold=True, color=_CHARCOAL, align="right")
        doc.line(M, doc.y - 6, W - M, doc.y - 6, color=_RULE, width=0.4)
        doc.y -= 21

    # Daily totals row
    doc.rect(M, doc.y - 4, W - 2 * M, 18, _SEC_BG)
    doc.text(M + 6, doc.y + 1, "Hours per day", 9, bold=True, color=_CHARCOAL)
    for i, dt in enumerate(day_totals):
        cx = M + name_w + pos_w + i * day_w + day_w / 2
        doc.text(cx, doc.y + 1, f"{dt:g}", 9, bold=True, color=_CHARCOAL, align="center")
    doc.text(W - M - 6, doc.y + 1, f"{grand_total:g}", 9.5, bold=True, color=_CHARCOAL, align="right")
    doc.y -= 26

    if meta["schedule_notes"]:
        doc.text(M, doc.y, "Notes:", 9, bold=True, color=_CHARCOAL)
        doc.y -= 13
        for line in _pdf.wrap(meta["schedule_notes"], 8.5, W - 2 * M):
            doc.text(M, doc.y, line, 8.5, color=_CHARCOAL)
            doc.y -= 12

    _add_page_footers(doc, has_flags=False)
    doc.save(path)


# ---- Valid Zero-Dependency Excel (.xlsx) Export -------------------------------

def _col_letter(idx):
    """1 -> 'A', 2 -> 'B', ..."""
    out = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


def _build_sheet_xml(rows, col_widths):
    """Build valid OOXML worksheet XML from rows of cell tuples:
    (type, value, style_id) where type is 's' (string), 'n' (number), or None (blank)."""
    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
    ]
    if col_widths:
        parts.append("<cols>")
        for i, w in enumerate(col_widths, 1):
            parts.append(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>')
        parts.append("</cols>")
    parts.append("<sheetData>")
    for r_idx, row in enumerate(rows, 1):
        parts.append(f'<row r="{r_idx}">')
        for c_idx, cell in enumerate(row, 1):
            if cell is None:
                continue
            ctype, val, style = cell
            ref = f"{_col_letter(c_idx)}{r_idx}"
            s_attr = f' s="{style}"' if style else ""
            if ctype == "s":
                parts.append(f'<c r="{ref}" t="inlineStr"{s_attr}><is><t>{_xml_esc(str(val))}</t></is></c>')
            elif ctype == "n" and val is not None:
                parts.append(f'<c r="{ref}"{s_attr}><v>{val}</v></c>')
        parts.append("</row>")
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


_STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="2">
    <numFmt numFmtId="164" formatCode="#,##0.00"/>
    <numFmt numFmtId="165" formatCode="0.0%"/>
  </numFmts>
  <fonts count="3">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><name val="Calibri"/></font>
  </fonts>
  <fills count="6">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE3EAF2"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFF3C4"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFF0B3"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF6D5D0"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border><left/><right/><top style="thin"><color rgb="FF888888"/></top><bottom style="thin"><color rgb="FF888888"/></bottom><diagonal/></border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="11">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="164" fontId="1" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="1" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="0" fontId="1" fillId="3" borderId="1" xfId="0"/>
    <xf numFmtId="164" fontId="1" fillId="3" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="1" fillId="3" borderId="1" xfId="0" applyNumberFormat="1"/>
  </cellXfs>
</styleSheet>"""


def pl_excel(db, report, path):
    """Export Prime Cost & P&L to a valid .xlsx workbook.
    Year view includes a second 'Quarterly Breakdown' worksheet (Q1-Q4 + FY Total).
    """
    cur = db.currency() or "$"
    name = db.restaurant_name() or "BrigadeOS"

    def _p(v):
        return None if v is None else round(v / 100.0, 6)

    def _flag_txt(flag):
        if flag == "red":
            return "OVER TARGET (RED)"
        if flag == "warn":
            return "WARNING (YELLOW)"
        return ""

    rows = [
        [("s", f"Prime Cost & P&L - {report['period_label']}", 1)],
        [("s", f"{name}  |  {report['date_range_label']}", 0)],
        [],
        [("s", "Line Item", 2), ("s", f"Amount ({cur})", 2), ("s", "% of Sales", 2), ("s", "Target Check", 2)],
    ]

    def add_sec(title):
        rows.append([("s", title, 2), ("s", "", 2), ("s", "", 2), ("s", "", 2)])

    def add_line(label, amt, pct=None, bold=False, flag=None, prime=False):
        if prime:
            rows.append([
                ("s", label, 8),
                ("n", round(amt, 2), 9),
                ("n", _p(pct), 10) if pct is not None else ("s", "-", 8),
                ("s", _flag_txt(flag), 8),
            ])
        elif bold:
            rows.append([
                ("s", label, 3),
                ("n", round(amt, 2), 5),
                ("n", _p(pct), 7) if pct is not None else ("s", "-", 3),
                ("s", _flag_txt(flag), 3),
            ])
        else:
            rows.append([
                ("s", label, 0),
                ("n", round(amt, 2), 4),
                ("n", _p(pct), 6) if pct is not None else ("s", "-", 0),
                ("s", _flag_txt(flag), 0),
            ])

    s = report["sales"]
    c = report["cost_of_sales"]
    gp = report["gross_profit"]
    lb = report["labor"]
    pc = report["prime_cost"]
    oc = report["other_controllable"]
    ci = report["controllable_income"]
    nc = report["non_controllable"]
    oi = report["operating_income"]
    np = report["net_profit"]
    fl = report["flags"]

    add_sec("SALES")
    add_line("  Food Sales", s["food"], s["food_pct"])
    add_line("  Beverage Sales", s["bev"], s["bev_pct"])
    add_line("Total Sales", s["total"], s["total_pct"], bold=True)

    add_sec("COST OF SALES")
    add_line("  Food Cost", c["food"], c["food_pct"], flag=fl["food_cost"])
    add_line("  Beverage Cost", c["bev"], c["bev_pct"], flag=fl["bev_cost"])
    add_line("Total Cost of Sales", c["total"], c["total_pct"], bold=True)

    add_line("GROSS PROFIT", gp["total"], gp["pct"], bold=True)

    add_sec("LABOR")
    add_line("  Management", lb["management"], lb["management_pct"])
    add_line("  Staff / Hourly", lb["staff"], lb["staff_pct"])
    add_line(f"  Payroll Taxes & Benefits ({lb['benefits_pct_rate']:g}%)", lb["benefits"], lb["benefits_pct"])
    add_line("Total Labor", lb["total"], lb["total_pct"], bold=True, flag=fl["labor"])

    add_line("PRIME COST (Cost of Sales + Labor)", pc["total"], pc["pct"], prime=True, flag=fl["prime_cost"])

    if oc["groups"]:
        add_sec("OTHER CONTROLLABLE EXPENSES")
        for g in oc["groups"]:
            rows.append([("s", f"  {g['name']}", 3)])
            for ln in g["lines"]:
                add_line(f"    {ln['name']}", ln["amount"], ln["pct"])
            add_line(f"  Total {g['name']}", g["total"], g["pct"], bold=True)
        add_line("Total Other Controllable Expenses", oc["total"], oc["pct"], bold=True)

    add_line("CONTROLLABLE INCOME", ci["total"], ci["pct"], bold=True)

    if nc["groups"]:
        add_sec("NON-CONTROLLABLE EXPENSES")
        for g in nc["groups"]:
            rows.append([("s", f"  {g['name']}", 3)])
            for ln in g["lines"]:
                add_line(f"    {ln['name']}", ln["amount"], ln["pct"])
            add_line(f"  Total {g['name']}", g["total"], g["pct"], bold=True)
        add_line("Total Non-Controllable Expenses", nc["total"], nc["pct"], bold=True)

    add_line("OPERATING INCOME", oi["total"], oi["pct"], bold=True)
    add_line("NET PROFIT", np["total"], np["pct"], bold=True)

    sheets = [("Prime Cost & P&L", _build_sheet_xml(rows, [38, 16, 14, 20]))]

    if report["period_type"] == "year" and report.get("quarters"):
        q_rows = [
            [("s", f"Quarterly Breakdown - {report['period_label']}", 1)],
            [("s", f"{name}  |  {report['date_range_label']}", 0)],
            [],
            [
                ("s", "Quarter", 2),
                ("s", f"Sales ({cur})", 2),
                ("s", f"Food Cost ({cur})", 2),
                ("s", "Food Cost %", 2),
                ("s", f"Labor ({cur})", 2),
                ("s", "Labor %", 2),
                ("s", f"Prime Cost ({cur})", 2),
                ("s", "Prime Cost %", 2),
                ("s", f"Net Profit ({cur})", 2),
            ],
        ]
        for q in report["quarters"]:
            q_rows.append([
                ("s", q["label"], 0),
                ("n", round(q["sales"], 2), 4),
                ("n", round(q["food_cost"], 2), 4),
                ("n", _p(q["food_cost_pct"]), 6) if q["food_cost_pct"] is not None else ("s", "-", 0),
                ("n", round(q["labor"], 2), 4),
                ("n", _p(q["labor_pct"]), 6) if q["labor_pct"] is not None else ("s", "-", 0),
                ("n", round(q["prime_cost"], 2), 4),
                ("n", _p(q["prime_cost_pct"]), 6) if q["prime_cost_pct"] is not None else ("s", "-", 0),
                ("n", round(q["net_profit"], 2), 4),
            ])
        q_rows.append([
            ("s", "Fiscal Year Total", 3),
            ("n", round(s["total"], 2), 5),
            ("n", round(c["food"], 2), 5),
            ("n", _p(c["food_pct"]), 7) if c["food_pct"] is not None else ("s", "-", 3),
            ("n", round(lb["total"], 2), 5),
            ("n", _p(lb["total_pct"]), 7) if lb["total_pct"] is not None else ("s", "-", 3),
            ("n", round(pc["total"], 2), 5),
            ("n", _p(pc["pct"]), 7) if pc["pct"] is not None else ("s", "-", 3),
            ("n", round(np["total"], 2), 5),
        ])
        sheets.append(("Quarterly Breakdown", _build_sheet_xml(q_rows, [28, 15, 15, 13, 15, 13, 15, 13, 15])))

    # Package as valid OOXML .xlsx
    ct_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    wb_sheets = []
    wb_rels = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]
    for i, (sname, _) in enumerate(sheets, 1):
        ct_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets.append(f'<sheet name="{_xml_esc(sname)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(ct_overrides) + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(wb_rels) + "</Relationships>"
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/styles.xml", _STYLES_XML)
        for i, (_, sxml) in enumerate(sheets, 1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sxml)
