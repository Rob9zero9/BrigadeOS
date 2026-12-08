# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""A tiny PDF writer (no extra packages) and the two print layouts."""
import datetime

from . import rules, units
from .labels import title_case

# PDF points: 1 inch = 72 pt.
PAGE_SIZES = {
    "A4": (595.28, 841.89),       # 210 x 297 mm
    "Letter": (612.0, 792.0),     # 8.5 x 11 in
}
MARGIN = 50
CHARCOAL = (0.17, 0.18, 0.2)
STEEL = (0.48, 0.53, 0.58)
RULE = (0.78, 0.8, 0.82)
FLAG = (0.54, 0.11, 0.07)

# Approximate Helvetica widths (per 1000 em) for wrapping and right-aligning.
_NARROW = set("ijlI.,:;'!|() ")
_WIDE = set("mwMW@%₩")


def text_width(s, size, bold=False):
    w = 0
    for ch in s:
        if ch in _NARROW:
            w += 278
        elif ch in _WIDE:
            w += 833
        elif ch.isupper():
            w += 667
        elif ch.isdigit() or ch in "$£€":
            w += 556
        else:
            w += 530
    return w * size / 1000.0 * (1.06 if bold else 1.0)


def wrap(s, size, width, bold=False):
    out = []
    for para in (s or "").split("\n"):
        line = ""
        for word in para.split(" "):
            trial = (line + " " + word) if line else word
            if text_width(trial, size, bold) <= width or not line:
                line = trial
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def _esc(s):
    b = s.encode("cp1252", "replace")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


# 0.3.7: the won sign. The built-in PDF fonts (Helvetica, WinAnsi) have no ₩, so it is drawn
# as a W with an = printed over its middle, in the same line of text: "(W) 764 (=) -180" moves
# back half a W and half an = (Helvetica: W is 944 wide, = is 584), prints the =, then moves
# on to the end of the W. It reads as ₩ and needs no extra font file.
WON_TJ = b"W) 764 (=) -180 ("


def _show(s):
    """The PDF text operator for one string: '(...) Tj', or a TJ array when it has a ₩."""
    if "₩" not in s:
        return b"(" + _esc(s) + b") Tj"
    return b"[(" + WON_TJ.join(_esc(p) for p in s.split("₩")) + b")] TJ"


def page_size(name="A4"):
    return PAGE_SIZES.get(name, PAGE_SIZES["A4"])


class PDF:
    def __init__(self, size="A4"):
        self.size = page_size(size)
        self.pages = []
        self.page_links = []     # 0.3.8: clickable web links, one list per page
        self.new_page()

    def new_page(self):
        self.ops = []
        self.pages.append(self.ops)
        self.links = []
        self.page_links.append(self.links)
        self.y = self.size[1] - MARGIN

    def text(self, x, y, s, size=10, bold=False, color=CHARCOAL, align="left"):
        if align == "right":
            x -= text_width(s, size, bold)
        elif align == "center":
            x -= text_width(s, size, bold) / 2
        font = "/F2" if bold else "/F1"
        self.ops.append(b"%.3f %.3f %.3f rg BT %s %.1f Tf %.2f %.2f Td " %
                        (*color, font.encode(), size, x, y) + _show(s) + b" ET")

    def line(self, x1, y1, x2, y2, color=RULE, width=0.7):
        self.ops.append(b"%.3f %.3f %.3f RG %.2f w %.2f %.2f m %.2f %.2f l S" %
                        (*color, width, x1, y1, x2, y2))

    def rect(self, x, y, w, h, color):
        self.ops.append(b"%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f" % (*color, x, y, w, h))

    def link(self, x, y, w, h, url):
        """Make the box (x, y, w, h) a clickable web link (opens in the browser)."""
        self.links.append((x, y, w, h, url))

    def need(self, height):
        if self.y - height < MARGIN:
            self.new_page()

    def save(self, path):
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
        kids = []
        for ops, links in zip(self.pages, self.page_links):
            stream = b"\n".join(ops)
            objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
            content_no = len(objs)
            annots = []
            for x, y, w, h, url in links:
                safe = url.encode("ascii", "ignore").replace(b"\\", b"\\\\") \
                          .replace(b"(", b"\\(").replace(b")", b"\\)")
                objs.append(b"<< /Type /Annot /Subtype /Link /Rect [%.2f %.2f %.2f %.2f] "
                            b"/Border [0 0 0] /A << /S /URI /URI (%s) >> >>"
                            % (x, y, x + w, y + h, safe))
                annots.append(len(objs))
            extra = (b" /Annots [" + b" ".join(b"%d 0 R" % a for a in annots) + b"]"
                     if annots else b"")
            objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
                        b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R%s >>"
                        % (self.size[0], self.size[1], content_no, extra))
            kids.append(len(objs))
        objs[1] = (b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % k for k in kids) +
                   b"] /Count %d >>" % len(kids))
        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, o in enumerate(objs, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
        for off in offsets:
            out += b"%010d 00000 n \n" % off
        out += (b"trailer\n<< /Size %d /Root 1 0 R /Producer (BrigadeOS) >>\nstartxref\n%d\n%%%%EOF\n"
                % (len(objs) + 1, xref))
        with open(path, "wb") as f:
            f.write(bytes(out))


# ----------------------------------------------------------------------
LINK = (0.05, 0.33, 0.70)          # a clickable web link: blue, underlined


def _money(cur, v, small=False):
    if v is None:
        return "—"
    return rules.format_money(v, cur, small)


def _header(pdf, db, title, subtitle):
    W = pdf.size[0]
    name = db.restaurant_name()
    if name:
        pdf.text(MARGIN, pdf.y, name, 11, color=STEEL)
        pdf.y -= 22
    pdf.text(MARGIN, pdf.y, title, 20, bold=True)
    pdf.y -= 16
    pdf.text(MARGIN, pdf.y, subtitle, 9, color=STEEL)
    pdf.y -= 8
    pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y, color=CHARCOAL, width=1.2)
    pdf.y -= 20


def _flag(pdf, allergens):
    if not allergens:
        return
    W = pdf.size[0]
    msg = ("ALLERGEN FLAG: contains a flagged House-Made item (" + ", ".join(allergens) +
           "). See the notes for details.")
    lines = wrap(msg, 10, W - 2 * MARGIN - 16, True)
    h = 14 * len(lines) + 10
    pdf.need(h + 10)
    pdf.rect(MARGIN, pdf.y - h + 12, W - 2 * MARGIN, h, (0.97, 0.86, 0.84))
    for ln in lines:
        pdf.text(MARGIN + 8, pdf.y, ln, 10, bold=True, color=FLAG)
        pdf.y -= 14
    pdf.y -= 14


# 0.3.9: the Contains: line, coloured like the LOW flag on screen (#F6D5D0 / #8A1C12)
LOW_BG = (0.965, 0.835, 0.816)


def _contains(pdf, card, gap=12):
    """'Contains: Milk, Wheat' in a highlighted band (nothing when the dish has none)."""
    from .costing import contains_text
    text = contains_text(card.get("contains"))
    if not text:
        return
    W = pdf.size[0]
    lines = wrap(text, 10.5, W - 2 * MARGIN - 16, True)
    h = 14 * len(lines) + 8
    pdf.need(h + gap)
    pdf.rect(MARGIN, pdf.y - h + 12, W - 2 * MARGIN, h, LOW_BG)
    for ln in lines:
        pdf.text(MARGIN + 8, pdf.y, ln, 10.5, bold=True, color=FLAG)
        pdf.y -= 14
    pdf.y -= gap


def _cross_contact(pdf, card, gap=10):
    """'Cross-contact: shared fryer with fish' (the dish's optional note)."""
    note = card.get("cross_contact")
    if not note:
        return
    W = pdf.size[0]
    label = "Cross-contact: "
    lines = wrap(label + note, 10, W - 2 * MARGIN, False)
    pdf.need(14 * len(lines) + gap)
    for i, ln in enumerate(lines):
        if i == 0:
            pdf.text(MARGIN, pdf.y, label, 10, bold=True, color=FLAG)
            pdf.text(MARGIN + text_width(label, 10, True), pdf.y, ln[len(label):], 10)
        else:
            pdf.text(MARGIN, pdf.y, ln, 10)
        pdf.y -= 14
    pdf.y -= gap


def _scaled_note(card):
    if card["factor"] == 1:
        return ""
    batch = ""
    if card["yield_amount"]:
        unit = "" if units.blank_unit(card["yield_unit"]) else f" {card['yield_unit']}"
        batch = f"  ·  batch {units.fmt(card['yield_amount'])}{unit}"
    return (f"Scaled copy  ·  factor {units.fmt(card['factor'])}{batch}  ·  "
            f"printed {datetime.date.today().isoformat()}  ·  the saved dish is unchanged")


def _shown(amount, unit, system, pack_count=None, scaled=False, kitchen=False):
    """'250 g'. A serving size or yield saved without a unit prints as just the number
    (Fix after 0.3.9: it used to stop the whole printout with "Unknown unit 'None'").
    0.3.16: kitchen=True is for a recipe's ingredient lines only: U.S. volume prints in
    tsp / tbsp / cup / qt / gal."""
    if kitchen:
        v, u = units.kitchen_display(amount, unit, system, pack_count)
        return f"{units.kitchen_amount(v, u, scaled)} {u}".rstrip()
    v, u = units.display_safe(amount, unit, system, pack_count)
    return f"{(units.fmt_amount if scaled else units.fmt)(v)} {u}".rstrip()


def recipe_pdf(db, recipe_id, path, system="Metric", factor=1.0, size=None):
    from .costing import cost_card
    from . import purchase
    # 0.3.15: automatic portions = batch yield / serving size, the same number the dish
    # screen shows. Without this a scaled PDF header could read "Portions: 2" (1 x factor).
    purchase.sync_auto_portions(db, recipe_id)
    card = cost_card(db, recipe_id, factor)
    r = card["recipe"]
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    sub = ["Recipe"]
    if r.get("category"):                       # 0.3.16
        sub.append(f"Category: {r['category']}")
    if r.get("station"):
        sub.append(f"Station: {r['station']}")
    if card["yield_amount"]:
        sub.append(f"Yield: {_shown(card['yield_amount'], card['yield_unit'], system)}")
    sub.append(f"Portions: {units.fmt(card['portions'])}")
    if r.get("serving_size"):
        sub.append(f"Serving: {_shown(r['serving_size'], r['serving_unit'], system)}")
    _header(pdf, db, r["name"], "   ·   ".join(sub))
    note = _scaled_note(card)
    if note:
        pdf.text(MARGIN, pdf.y, note, 9, bold=True, color=STEEL)
        pdf.y -= 26
    pdf.text(MARGIN, pdf.y, "INGREDIENTS", 10, bold=True, color=STEEL)
    pdf.y -= 16
    _contains(pdf, card, gap=6)          # 0.3.9: right under the Ingredients header
    costed = {c["line"]["id"]: c for c in card["lines"]}
    for ln in db.list_lines(recipe_id):
        pdf.need(16)
        if ln["kind"] == "costed":
            c = costed[ln["id"]]
            pdf.text(MARGIN + 110, pdf.y, c["name"], 10.5)
            pdf.text(MARGIN + 95, pdf.y, _shown(c["amount"], c["unit"], system, c["pack_count"],
                                                scaled=factor != 1, kitchen=True),
                     10.5, bold=True, align="right")
        else:
            if ln.get("amount") and ln.get("unit"):     # an uncosted line with an amount
                pdf.text(MARGIN + 95, pdf.y, _shown(ln["amount"] * factor, ln["unit"], system,
                                                    None, scaled=factor != 1, kitchen=True),
                         10.5, bold=True, align="right")
            pdf.text(MARGIN + 110, pdf.y, ln["text"], 10.5, color=STEEL)
        pdf.y -= 15
    pdf.y -= 12

    steps = db.list_steps(recipe_id)
    if steps or card.get("cross_contact"):
        pdf.need(40)
        pdf.text(MARGIN, pdf.y, "METHOD", 10, bold=True, color=STEEL)
        pdf.y -= 16
        _cross_contact(pdf, card, gap=4)  # 0.3.9: above Step 1
        for i, st in enumerate(steps, 1):
            extra = "   ".join(x for x in (units.both_temps(st["temp"], st["temp_unit"]),
                                           units.time_text(st["time"], st["time_unit"])) if x)
            lines = wrap(st["text"], 10.5, W - 2 * MARGIN - 30)
            pdf.need(15 * len(lines) + (14 if extra else 0) + 6)
            pdf.text(MARGIN, pdf.y, f"{i}.", 10.5, bold=True)
            for t in lines:
                pdf.text(MARGIN + 24, pdf.y, t, 10.5)
                pdf.y -= 15
            if extra:
                pdf.text(MARGIN + 24, pdf.y, extra, 9.5, bold=True, color=STEEL)
                pdf.y -= 14
            pdf.y -= 5
        pdf.y -= 8

    if r.get("holding_temp") is not None:
        pdf.need(30)
        pdf.text(MARGIN, pdf.y, "HOLDING", 10, bold=True, color=STEEL)
        pdf.text(MARGIN + 80, pdf.y, "Hold at " + units.both_temps(r["holding_temp"],
                                                                     r["holding_temp_unit"]), 10.5)
        pdf.y -= 22

    if r.get("notes"):
        pdf.need(40)
        pdf.text(MARGIN, pdf.y, "NOTES", 10, bold=True, color=STEEL)
        pdf.y -= 16
        for t in wrap(r["notes"], 10.5, W - 2 * MARGIN):
            pdf.need(15)
            pdf.text(MARGIN, pdf.y, t, 10.5)
            pdf.y -= 15
    pdf.save(path)


def cost_card_pdf(db, recipe_id, path, system="Metric", factor=1.0, size=None):
    from .costing import cost_card
    from . import purchase
    # 0.3.15: automatic portions = batch yield / serving size, the same number the dish
    # screen shows. Without this a scaled PDF header could read "Portions: 2" (1 x factor).
    purchase.sync_auto_portions(db, recipe_id)
    card = cost_card(db, recipe_id, factor)
    r = card["recipe"]
    cur = db.currency() or ""
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    sub = ["Cost Card", f"Portions: {units.fmt(card['portions'])}"]
    if r.get("serving_size"):
        sub.append(f"Serving size: {_shown(r['serving_size'], r['serving_unit'], system)}")
    if r.get("prepared_by"):
        sub.append(f"Prepared by: {r['prepared_by']}")
    _header(pdf, db, r["name"], "   ·   ".join(sub))
    note = _scaled_note(card)
    if note:
        pdf.text(MARGIN, pdf.y, note, 9, bold=True, color=STEEL)
        pdf.y -= 26
    _contains(pdf, card)                 # 0.3.9
    _cross_contact(pdf, card)

    # 0.3.11: Unit Qty + Unit Size merged into one Amount column (70 g, 115 mL).
    AX, YX, UX = MARGIN + 278, MARGIN + 345, MARGIN + 432
    cols = [("Ingredient", MARGIN, "left"), ("Amount", AX, "right"),
            ("Yield %", YX, "right"), ("Unit Cost", UX, "right"),
            ("Total Cost", W - MARGIN, "right")]
    for title, x, al in cols:
        pdf.text(x, pdf.y, title, 9, bold=True, color=STEEL, align=al)
    pdf.y -= 6
    pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
    pdf.y -= 15
    for c in card["lines"]:
        pdf.need(16)
        name = c["name"]
        if not c.get("costed", True):
            name = c["name"] + "  (covered by Q-factor)"
            if c["amount"] is not None and c["unit"]:
                v, u = units.display_safe(c["amount"], c["unit"], system)   # price-per-unit unit
                kv, ku = units.kitchen_display(c["amount"], c["unit"], system)
                qty = units.kitchen_amount(kv, ku, scaled=card["factor"] != 1)
            else:
                v, u, qty, ku = None, "", "", ""
            pdf.text(MARGIN, pdf.y, name, 10, color=STEEL)
            pdf.text(AX, pdf.y, (f"{qty} {ku}".strip() if qty or ku else ""), 10, align="right")
            pdf.text(UX, pdf.y, _money(cur, 0) + (f"/{u}" if u else ""), 10,
                     align="right")
            pdf.text(W - MARGIN, pdf.y, _money(cur, 0), 10, align="right")
            pdf.y -= 15
            continue
        v, u = units.display_safe(c["amount"], c["unit"], system, c["pack_count"])
        uc = None
        if c["unit_cost"] is not None:
            try:
                uc = c["unit_cost"] * units.convert(1.0, u, c["unit"], c["pack_count"])
            except units.UnitError:
                uc = c["unit_cost"] if u == units.normalize(c["unit"]) else None
        pdf.text(MARGIN, pdf.y, name, 10)
        kv, ku = units.kitchen_display(c["amount"], c["unit"], system, c["pack_count"])
        amt = f"{units.kitchen_amount(kv, ku, scaled=card['factor'] != 1)} {ku}".strip()
        pdf.text(AX, pdf.y, amt, 10, align="right")
        pdf.text(YX, pdf.y, "—" if c.get("yield_pct") is None else units.fmt(c["yield_pct"]),
                 10, align="right")
        pdf.text(UX, pdf.y, rules.unit_cost_text(uc, u, cur), 10, align="right")
        pdf.text(W - MARGIN, pdf.y, _money(cur, c["total"]), 10, align="right")
        pdf.y -= 15
    pdf.line(MARGIN, pdf.y + 5, W - MARGIN, pdf.y + 5)
    pdf.y -= 12

    rows = [("Food total", _money(cur, card["food_total"]), True),
            (f"Q-factor {units.fmt(card['q_pct'])}%", _money(cur, card["q_money"]), False),
            ("Total after Q-factor", _money(cur, card["total_after_q"]), True),
            (f"Portion cost (÷ {units.fmt(card['portions'])} "
             f"portion{'' if card['portions'] == 1 else 's'})",
             _money(cur, card["portion_cost"]), True),
            (f"COGS {units.fmt(card['cogs_pct'])}%", "", False),
            (f"Suggested selling price (at {units.fmt(card['cogs_pct'])}% COGS)",
             _money(cur, card["selling_price"]), True),
            ("Gross Profit (at suggested price)", _money(cur, card["gross_profit"]), True)]
    if card["menu_price"] is not None:
        rows += [
            (f"Menu price", _money(cur, card["menu_price"]), True),
            (f"Food cost at menu price", f"{units.fmt(card['actual_food_cost_pct'])}%", True),
            ("Gross Profit (at menu price)", _money(cur, card["actual_gross_profit"]), True),
        ]
    pdf.need(18 * len(rows))
    for label, val, bold in rows:
        label, size = title_case(label), 10.5
        room = 230 - text_width(val, 10.5, bold) - 10     # never run into the number
        while size > 7.5 and text_width(label, size, bold) > room:
            size -= 0.5
        pdf.text(W - MARGIN - 230, pdf.y, label, size, bold=bold)
        pdf.text(W - MARGIN, pdf.y, val, 10.5, bold=bold, align="right")
        pdf.y -= 17
    if card["errors"]:
        pdf.y -= 8
        for e in card["errors"]:
            pdf.text(MARGIN, pdf.y, "Not costed: " + e, 9, color=FLAG)
            pdf.y -= 12
    pdf.y -= 10
    pdf.text(MARGIN, pdf.y, "Unit Cost is the EP cost: the AP price ÷ the Yield % from "
             "Inventory. Seasonings and uncosted recipe lines are covered by the Q-factor.",
             8.5, color=STEEL)
    pdf.save(path)


# ----------------------------------------------------------------------
def _today():
    return datetime.date.today().isoformat()


def order_sheet_pdf(db, path, size=None):
    """Order Sheet (spec section 10): item, par, quantity to order, grouped by vendor.
    Quantities are whole pack units. The app only makes the file; it never emails it."""
    from .orders import order_lines
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    groups = order_lines(db)
    _header(pdf, db, "Order Sheet", f"{_today()}   ·   quantity = par - on hand, rounded up "
                                    "to whole units or whole cases")
    if not groups:
        pdf.text(MARGIN, pdf.y, "Nothing to order. An item is listed only when it has a par and "
                 "what is on hand is below it.", 11)
    qx = W - MARGIN
    parx = W - MARGIN - 175
    for vendor, lines in groups:
        pdf.need(30 + 18 * min(len(lines), 3))
        pdf.text(MARGIN, pdf.y, vendor.upper(), 10.5, bold=True, color=STEEL)
        pdf.text(parx, pdf.y, "Par", 9, bold=True, color=STEEL, align="right")
        pdf.text(qx, pdf.y, "Order", 9, bold=True, color=STEEL, align="right")
        pdf.y -= 6
        pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
        pdf.y -= 16
        for ln in lines:
            pdf.need(18)
            pdf.text(MARGIN, pdf.y, ln["description"], 10.5)
            pdf.text(parx, pdf.y, f"{units.fmt(ln['par'])} {rules.unit_label(ln['par'], ln['unit'])}",
                     10.5, align="right")
            pdf.text(qx, pdf.y, ln["qty_text"], 10.5, bold=True, align="right")
            pdf.y -= 17
        pdf.y -= 14
    pdf.save(path)


def count_sheet_pdf(db, path, size=None):
    """Count sheet by storage area (spec section 9): walk the shelves and write what is
    there. Items below a set par are shaded and marked LOW."""
    from .orders import count_sheet
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    first = True
    any_rows = False
    for area, rows in count_sheet(db):
        if not rows:
            continue
        any_rows = True
        if not first:
            pdf.new_page()
        first = False
        _header(pdf, db, f"Inventory Count: {area}", f"{_today()}   ·   counted by: "
                                                     "______________________")
        if area == "Chemical":
            pdf.text(MARGIN, pdf.y + 4, "Keep the SDS (safety data sheets) binder with these.",
                     9, color=STEEL)
            pdf.y -= 12
        x_unit, x_par, x_last, x_count, x_order = (MARGIN + 175, MARGIN + 240, MARGIN + 305,
                                                   MARGIN + 320, W - MARGIN)
        def heads():
            for t, x, al in (("Item", MARGIN, "left"), ("Unit", x_unit, "left"),
                             ("Par", x_par, "right"), ("Last Count", x_last, "right"),
                             ("Counted", x_count, "left"), ("Order", x_order, "right")):
                pdf.text(x, pdf.y, t, 9, bold=True, color=STEEL, align=al)
            pdf.y -= 6
            pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
            pdf.y -= 17
        heads()
        for r in rows:
            if pdf.y - 24 < MARGIN:
                pdf.new_page()
                pdf.y -= 0
                heads()
            if r["low"]:
                pdf.rect(MARGIN - 4, pdf.y - 6, W - 2 * MARGIN + 8, 20, (0.97, 0.86, 0.84))
            name = r["description"] + ("  (allergen)" if r["allergen"] else "") + ("  LOW" if r["low"] else "")
            while text_width(name, 10.5) > 165 and len(name) > 4:
                name = name[:-2]
            pdf.text(MARGIN, pdf.y, name, 10.5, color=FLAG if r["low"] else CHARCOAL,
                     bold=r["low"])
            pdf.text(x_unit, pdf.y, r["unit"], 10.5)
            pdf.text(x_par, pdf.y, units.fmt(r["par"]) if r["par"] is not None else "",
                     10.5, align="right")
            pdf.text(x_last, pdf.y, units.fmt(r["on_hand"]), 10.5, align="right")
            pdf.line(x_count, pdf.y - 2, x_count + 42, pdf.y - 2, color=(0.5, 0.5, 0.5))
            if r["low"]:
                pdf.text(x_order, pdf.y, f"Order {r['order_text']}", 9.5, bold=True,
                         color=FLAG, align="right")
            pdf.y -= 24
    if not any_rows:
        _header(pdf, db, "Inventory Count", _today())
        pdf.text(MARGIN, pdf.y, "No inventory items yet.", 11)
    pdf.save(path)


# ----------------------------------------------------------------------
USDA_AH102 = ("USDA AH-102: Matthews, R.H. and Garrison, Y.J. (1975). Food Yields Summarized "
              "by Different Stages of Preparation. Agriculture Handbook No. 102, U.S. "
              "Department of Agriculture. Public domain.")
YIELDS_NOTE = ("Trim Yield % = what is left after trimming (AP to EP), never over 100%. "
               "Cooked Yield % = cooked weight from the dry weight (rice, pasta, beans) and "
               "can be over 100%. Only Trim Yield % goes in an item's Yield % in Inventory.")


def yields_pdf(db, path, size=None):
    """0.3.6: the Yields reference page, one section per category, printed or saved like a
    recipe. Every number is the one in your list (edited ones included)."""
    from . import rules
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    _header(pdf, db, "Yields", f"{_today()}   ·   reference list (edit it in Inventory > Yields)")
    for line in wrap(YIELDS_NOTE, 9, W - 2 * MARGIN):
        pdf.text(MARGIN, pdf.y, line, 9, color=STEEL)
        pdf.y -= 12
    pdf.y -= 8
    xt, xc, xs = MARGIN + 300, MARGIN + 380, MARGIN + 392
    used_usda = False

    def heads():
        for t, x, al in (("Item", MARGIN, "left"), ("Trim Yield %", xt, "right"),
                         ("Cooked Yield %", xc, "right"), ("Source", xs, "left")):
            pdf.text(x, pdf.y, t, 9, bold=True, color=STEEL, align=al)
        pdf.y -= 6
        pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
        pdf.y -= 14

    for cat in rules.YIELD_CATEGORIES:
        rows = db.list_yields(cat)
        if not rows:
            continue
        pdf.need(60)
        pdf.text(MARGIN, pdf.y, cat.upper(), 10.5, bold=True, color=STEEL)
        pdf.y -= 16
        heads()
        for r in rows:
            name = r["item"]
            while text_width(name, 10) > 240 and len(name) > 4:
                name = name[:-2]
            if name != r["item"]:
                name = name.rstrip(" ,") + "..."
            if pdf.y - 14 < MARGIN:
                pdf.new_page()
                heads()
            src = r["source"] or ""
            used_usda = used_usda or "USDA" in src or "USDA" in (r["notes"] or "")
            while text_width(src, 9) > W - MARGIN - xs and len(src) > 4:
                src = src[:-2]
            pdf.text(MARGIN, pdf.y, name, 10)
            pdf.text(xt, pdf.y, units.fmt(r["trim_pct"]), 10, align="right")
            pdf.text(xc, pdf.y, units.fmt(r["cooked_pct"]), 10, align="right")
            pdf.text(xs, pdf.y, src, 9, color=STEEL)
            pdf.y -= 14
        pdf.y -= 12
    if used_usda:
        pdf.need(40)
        for line in wrap(USDA_AH102, 8.5, W - 2 * MARGIN):
            pdf.text(MARGIN, pdf.y, line, 8.5, color=STEEL)
            pdf.y -= 11
    pdf.save(path)


SDS_NOTE = ("Safety Data Sheets for every chemical in Inventory. Keep this list in the SDS "
            "binder or by the chemical shelf. Open a link to see or print the full sheet.")


def _chop(s, size, width):
    """Split one long word (a web link) into lines that fit the width, letter by letter."""
    out, line = [], ""
    for ch in s:
        if line and text_width(line + ch, size) > width:
            out.append(line)
            line = ch
        else:
            line += ch
    return out + ([line] if line else [])


def _cell(s, size, width):
    lines = []
    for ln in wrap(s, size, width):
        lines += _chop(ln, size, width) if text_width(ln, size) > width else [ln]
    return lines or [""]


def sds_list_pdf(db, path, size=None):
    """0.3.7: one page (or more) listing every Chemical item and its SDS web link: Item,
    Vendor, Storage Area, SDS Link. Built the same way as the Yields list."""
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    items = db.list_items("Chemical")
    _header(pdf, db, "SDS List", f"{_today()}   ·   {len(items)} chemical item"
                                 f"{'' if len(items) == 1 else 's'}")
    for line in wrap(SDS_NOTE, 9, W - 2 * MARGIN):
        pdf.text(MARGIN, pdf.y, line, 9, color=STEEL)
        pdf.y -= 12
    pdf.y -= 8
    xv, xa, xl = MARGIN + 150, MARGIN + 255, MARGIN + 330
    widths = (xv - MARGIN - 8, xa - xv - 8, xl - xa - 8, W - MARGIN - xl)

    def heads():
        for t, x in (("Item", MARGIN), ("Vendor", xv), ("Storage Area", xa), ("SDS Link", xl)):
            pdf.text(x, pdf.y, t, 9, bold=True, color=STEEL)
        pdf.y -= 6
        pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
        pdf.y -= 14

    heads()
    if not items:
        pdf.text(MARGIN, pdf.y, "No Chemical items yet. Add them in Inventory, Chemical tab.",
                 10, color=STEEL)
    for it in items:
        link = (it.get("sds") or "").strip()
        cols = [_cell(it["description"], 10, widths[0]),
                _cell(it.get("vendor") or "", 10, widths[1]),
                _cell(it["area"], 10, widths[2]),
                _cell(link or "None yet: ask the vendor", 8.5, widths[3])]
        h = max(len(c) for c in cols) * 12 + 6
        if pdf.y - h < MARGIN:
            pdf.new_page()
            heads()
        top = pdf.y
        from . import sds as _sds
        web = _sds.is_link(link)
        for (x, lines), sz in zip(zip((MARGIN, xv, xa, xl), cols), (10, 10, 10, 8.5)):
            y = top
            color = (FLAG if (x == xl and not link) else
                     (LINK if (x == xl and web) else (STEEL if x == xl else CHARCOAL)))
            for ln in lines:
                pdf.text(x, y, ln, sz, color=color)
                if x == xl and web:
                    # 0.3.8: the link is clickable in the PDF (opens the sheet in a browser)
                    lw = text_width(ln, sz)
                    pdf.line(x, y - 1.5, x + lw, y - 1.5, color=LINK, width=0.4)
                    pdf.link(x, y - 3, lw, sz + 3, _sds.web_address(link))
                y -= 12
        pdf.y = top - h + 6
        pdf.line(MARGIN, pdf.y + 8, W - MARGIN, pdf.y + 8, width=0.3)
        pdf.y -= 6
    pdf.save(path)
