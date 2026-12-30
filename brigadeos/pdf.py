# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""A tiny PDF writer (no extra packages) and the two print layouts."""
import datetime
import math

from . import rules, units, nutrition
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


def _plan_block(pdf, plan):
    """0.3.19: the Portion Calculator's PORTION PLAN lines (guests, pans, batches, cost) at
    the top of the scaled recipe. The first line is the date and setup, the rest bold."""
    if not plan:
        return
    W = pdf.size[0]
    pdf.text(MARGIN, pdf.y, "PORTION PLAN", 10, bold=True, color=STEEL)
    pdf.y -= 16
    for i, line in enumerate(plan):
        for t in wrap(line, 10.5, W - 2 * MARGIN, bold=i > 0):
            pdf.need(15)
            pdf.text(MARGIN, pdf.y, t, 10.5, bold=i > 0, color=STEEL if i == 0 else CHARCOAL)
            pdf.y -= 15
    pdf.y -= 10


def _nutrition_block(pdf, nutr):
    """0.3.25: 5-card NUTRITION PER PORTION block for printed recipe PDFs."""
    W = pdf.size[0]
    p = nutr["per_portion"]
    star = "*" if nutr["incomplete"] else ""
    note = nutrition.incomplete_note_text(nutr) if nutr["incomplete"] else ""
    note_lines = wrap(note, 8.5, W - 2 * MARGIN, bold=True) if note else []
    need_h = 74 + (14 * len(note_lines) + 8 if note_lines else 0)
    pdf.need(need_h)
    pdf.text(MARGIN, pdf.y, "NUTRITION PER PORTION", 10, bold=True, color=STEEL)
    pdf.y -= 10
    cards = [
        ("Calories", f"{nutrition.fmt_kcal(p['kcal'])}{star} kcal" if p["kcal"] is not None else "—"),
        ("Protein", f"{nutrition.fmt_macro(p['protein'])}{star} g" if p["protein"] is not None else "—"),
        ("Fat", f"{nutrition.fmt_macro(p['fat'])}{star} g" if p["fat"] is not None else "—"),
        ("Carbs", f"{nutrition.fmt_macro(p['carbs'])}{star} g" if p["carbs"] is not None else "—"),
        ("Sodium", f"{nutrition.fmt_sodium(p['sodium'])}{star} mg" if p["sodium"] is not None else "—"),
    ]
    gap = 6
    total_w = W - 2 * MARGIN
    card_w = (total_w - gap * (len(cards) - 1)) / len(cards)
    card_h = 44
    top_y = pdf.y
    for i, (lbl, val) in enumerate(cards):
        x = MARGIN + i * (card_w + gap)
        pdf.rect(x, top_y - card_h, card_w, card_h, (0.945, 0.953, 0.961))
        cx = x + card_w / 2.0
        pdf.text(cx, top_y - 14, lbl, 9, color=STEEL, align="center")
        pdf.text(cx, top_y - 33, val, 13, bold=True, color=CHARCOAL, align="center")
    pdf.y = top_y - card_h - 14
    if note_lines:
        for ln in note_lines:
            pdf.text(MARGIN, pdf.y, ln, 8.5, bold=True, color=FLAG)
            pdf.y -= 12
        pdf.y -= 6
    pdf.y -= 8


def recipe_pdf(db, recipe_id, path, system="Metric", factor=1.0, size=None, plan=None):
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
    _plan_block(pdf, plan)              # 0.3.19: Portion Calculator only (None for Scale…)
    # 0.3.25: Nutrition Per Portion cards on printed recipe PDF (omitted for Recipe Book).
    nutr = None if r.get("is_uncosted") else nutrition.recipe_nutrition(db, recipe_id)
    incomplete_ids = nutr["incomplete_line_ids"] if nutr else set()
    if nutr and nutr["has_any"] and nutr["per_portion"]:
        _nutrition_block(pdf, nutr)
    pdf.text(MARGIN, pdf.y, "INGREDIENTS", 10, bold=True, color=STEEL)
    pdf.y -= 16
    _contains(pdf, card, gap=6)          # 0.3.9: right under the Ingredients header
    costed = {c["line"]["id"]: c for c in card["lines"]}
    for ln in db.list_lines(recipe_id):
        pdf.need(16)
        if ln["kind"] == "costed":
            c = costed[ln["id"]]
            nm = c["name"] + (" *" if ln["id"] in incomplete_ids else "")
            pdf.text(MARGIN + 110, pdf.y, nm, 10.5)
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


# ---- 0.3.17: catering quote and packing checklist ------------------------------------------
def _box(pdf, x, y, w, h, color=RULE, width=0.8):
    """An empty outlined box; (x, y) is the lower left corner."""
    pdf.line(x, y, x + w, y, color, width)
    pdf.line(x + w, y, x + w, y + h, color, width)
    pdf.line(x + w, y + h, x, y + h, color, width)
    pdf.line(x, y + h, x, y, color, width)


def _fit(s, size, width, bold=False):
    """One line that fits the width; a long name is cut with an ellipsis."""
    if text_width(s, size, bold) <= width:
        return s
    while s and text_width(s + "…", size, bold) > width:
        s = s[:-1]
    return s.rstrip() + "…"


def _business_header(pdf, db, title, subtitle=""):
    """Business name and phone / email (Settings), then the page title."""
    W = pdf.size[0]
    name = db.restaurant_name()
    contact = db.business_contact()
    if name:
        pdf.text(MARGIN, pdf.y, name, 14, bold=True)
        pdf.y -= 15
    if contact:
        pdf.text(MARGIN, pdf.y, contact, 9.5, color=STEEL)
        pdf.y -= 14
    if name or contact:
        pdf.y -= 8
    pdf.text(MARGIN, pdf.y, title, 20, bold=True)
    if subtitle:
        pdf.text(W - MARGIN, pdf.y, subtitle, 9, color=STEEL, align="right")
    pdf.y -= 8
    pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y, color=CHARCOAL, width=1.2)
    pdf.y -= 18


def _info_pairs(pdf, pairs, cols=2, label_w=78):
    """Label: value pairs in two columns. Long values wrap inside their column."""
    W = pdf.size[0]
    colw = (W - 2 * MARGIN) / cols
    pairs = [(k, v) for k, v in pairs if v not in (None, "")]
    for i in range(0, len(pairs), cols):
        used = 1
        for j, (k, v) in enumerate(pairs[i:i + cols]):
            x = MARGIN + j * colw
            pdf.text(x, pdf.y, k, 9, bold=True, color=STEEL)
            lines = wrap(str(v), 10, colw - label_w - 10)
            for n, ln in enumerate(lines):
                pdf.text(x + label_w, pdf.y - 13 * n, ln, 10)
            used = max(used, len(lines))
        pdf.y -= 13 * used + 3


def _section(pdf, title):
    W = pdf.size[0]
    pdf.need(40)
    pdf.y -= 6
    pdf.text(MARGIN, pdf.y, title.upper(), 10, bold=True, color=STEEL)
    pdf.y -= 6
    pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y)
    pdf.y -= 15


def quote_pdf(db, ev, path, size=None):
    """The customer quote. Every item is listed by name with ONE price per person (per-item
    prices only when 'Show per-item prices' is ticked). Costs, Q and food cost % never print."""
    from . import catering
    calc = catering.compute(db, ev)
    cur = db.currency()
    pdf = PDF(size or db.page_size())
    W = pdf.size[0]
    right = W - MARGIN
    _business_header(pdf, db, "Catering Quote", f"Quote date {_today()}")
    _info_pairs(pdf, [
        ("Customer", ev.get("customer")), ("Event", ev.get("event_name")),
        ("Date", ev.get("date")), ("Guests", str(calc["headcount"]) if calc["headcount"] else ""),
        ("Address", ev.get("address")), ("Service", ev.get("service_style")),
        ("Final count due", ev.get("final_count_due")), ("Bar times", ev.get("bar_times")),
    ], label_w=88)
    if (ev.get("dietary") or "").strip():
        _info_pairs(pdf, [("Dietary notes", ev["dietary"].strip())], cols=1, label_w=88)
    show_each = bool(ev.get("show_item_prices"))
    included = [r for r in calc["rows"] if r["billing"] == "included"]
    separate = [r for r in calc["rows"] if r["billing"] == "separate"]
    _section(pdf, "Menu")
    for r in included:
        pdf.need(16)
        pdf.text(MARGIN + 8, pdf.y, r["name"], 10.5)
        if show_each:
            each = catering.item_price_pp(r, calc)
            if each is not None:
                pdf.text(right, pdf.y, _money(cur, each) + " per person", 10, align="right",
                         color=STEEL)
        pdf.y -= 15
    if not included:
        pdf.text(MARGIN + 8, pdf.y, "No menu items yet.", 10, color=STEEL)
        pdf.y -= 15
    pdf.y -= 4
    pdf.need(20)
    pdf.text(MARGIN, pdf.y, "Price per person", 11, bold=True)
    pdf.text(right - 150, pdf.y,
             f"{_money(cur, calc['price_pp'])} × {calc['headcount']} guests", 11,
             align="right")
    pdf.text(right, pdf.y, _money(cur, calc["food_total"]), 11, bold=True, align="right")
    pdf.y -= 18
    charges = [c for c in calc["charge_rows"] if abs(c["total"]) > 1e-9]
    if charges:
        _section(pdf, "Charges")
        for c in charges:
            pdf.need(16)
            pdf.text(MARGIN + 8, pdf.y, c["name"], 10.5)
            pdf.text(right, pdf.y, _money(cur, c["total"]), 10.5, align="right")
            pdf.y -= 15
    if separate:
        _section(pdf, "Billed on consumption (not in the total)")
        for r in separate:
            pdf.need(16)
            pdf.text(MARGIN + 8, pdf.y, r["name"], 10.5)
            if r["waived"]:
                txt = "Complimentary"
            elif r["price"] is None:
                txt = "Price on request"
            else:
                txt = f"{_money(cur, r['price'])} per {r['unit'] or 'unit'}, billed on consumption"
            pdf.text(right, pdf.y, txt, 10, align="right")
            pdf.y -= 15
    pdf.y -= 6
    pdf.need(110)
    pdf.line(right - 230, pdf.y + 8, right, pdf.y + 8, color=CHARCOAL, width=1)
    pdf.y -= 6
    tax_word = f"Tax ({units.fmt(calc['tax_pct'])}%)"
    for label, v, bold in (("Subtotal", calc["subtotal"], False),
                           (tax_word, calc["tax"], False),
                           ("Total", calc["total"], True),
                           ("Deposit paid", calc["deposit"], False),
                           ("Balance due", calc["balance"], True)):
        pdf.text(right - 230, pdf.y, label, 11, bold=bold)
        shown = _money(cur, v)
        if label == "Deposit paid" and v:
            shown = "-" + shown
        pdf.text(right, pdf.y, shown, 11, bold=bold, align="right")
        pdf.y -= 17
    ou = catering.over_under_text(ev.get("over_under_pct"))
    if ou:
        pdf.y -= 4
        for ln in wrap(ou, 9.5, W - 2 * MARGIN):
            pdf.need(14)
            pdf.text(MARGIN, pdf.y, ln, 9.5, color=STEEL)
            pdf.y -= 13
    notes = (ev.get("client_provides") or "").strip()
    lines = wrap(notes, 10, W - 2 * MARGIN - 20) if notes else []
    h = max(60, 24 + 13 * len(lines))
    pdf.y -= 8
    pdf.need(h + 10)
    top = pdf.y
    _box(pdf, MARGIN, top - h, W - 2 * MARGIN, h + 6)
    pdf.text(MARGIN + 10, top - 8, "CLIENT PROVIDES / NOTES", 9, bold=True, color=STEEL)
    for n, ln in enumerate(lines):
        pdf.text(MARGIN + 10, top - 24 - 13 * n, ln, 10)
    pdf.y = top - h - 14
    pdf.save(path)
    return calc


def checklist_pdf(db, checklist, ev, path, size=None):
    """A packing checklist to fill in by hand: two lists side by side, each row Item, Qty and
    Packed / Loaded / Returned boxes; user-named section headings; Packed by and Checked by
    lines with name and date; a blank Notes space at the bottom."""
    ev = ev or {}
    pdf = PDF(size or db.page_size())
    W, H = pdf.size
    _business_header(pdf, db, "Packing Checklist", checklist.get("name") or "")
    _info_pairs(pdf, [("Customer", ev.get("customer")), ("Event", ev.get("event_name")),
                      ("Date", ev.get("date")), ("Address", ev.get("address"))])
    # also show the blanks when an event field is empty, so it can be written in
    if not any(ev.get(k) for k in ("customer", "event_name", "date", "address")):
        for k in ("Customer", "Event", "Date", "Address"):
            pdf.text(MARGIN, pdf.y, k, 9, bold=True, color=STEEL)
            pdf.line(MARGIN + 78, pdf.y - 2, W / 2, pdf.y - 2)
            pdf.y -= 16
    pdf.y -= 4
    gap = 14
    colw = (W - 2 * MARGIN - gap) / 2
    box_w = 30
    qty_w = 34
    item_w = colw - qty_w - 3 * box_w
    row_h = 17
    footer_h = 150                    # sign-off lines and the Notes space on the last page
    rows = list(checklist.get("rows") or [])

    def col_head(x, y):
        pdf.rect(x, y - 5, colw, 17, (0.91, 0.92, 0.93))
        pdf.text(x + 4, y, "Item", 8.5, bold=True)
        pdf.text(x + item_w + qty_w - 4, y, "Qty", 8.5, bold=True, align="right")
        for k, word in enumerate(("Packed", "Loaded", "Returned")):
            pdf.text(x + item_w + qty_w + box_w * k + box_w / 2, y, word, 6.5, bold=True,
                     align="center")

    def draw_row(x, y, r):
        if r.get("kind") == "section":
            pdf.text(x + 2, y, _fit((r.get("name") or "").upper(), 9, colw - 4, True), 9, bold=True,
                     color=STEEL)
            pdf.line(x, y - 4, x + colw, y - 4, color=STEEL, width=0.8)
            return
        pdf.text(x + 4, y, _fit(r.get("name") or "", 9.5, item_w - 6), 9.5)
        q = r.get("qty")
        pdf.text(x + item_w + qty_w - 4, y, "" if q in (None, "") else units.fmt(float(q)),
                 9.5, align="right")
        for k in range(3):
            bx = x + item_w + qty_w + box_w * k + box_w / 2 - 5
            _box(pdf, bx, y - 2, 10, 10, color=CHARCOAL, width=0.7)
        pdf.line(x, y - 5, x + colw, y - 5, color=(0.88, 0.89, 0.9), width=0.5)

    def take(start, n):
        chunk = rows[start:start + n]
        # a heading never sits alone at the bottom of a column
        while len(chunk) > 1 and chunk[-1].get("kind") == "section" and \
                start + len(chunk) < len(rows):
            chunk = chunk[:-1]
        return chunk

    def draw_cols(top, cols):
        for c, chunk in enumerate(cols):
            x = MARGIN + c * (colw + gap)
            col_head(x, top)
            y = top - 22
            for r in chunk:
                draw_row(x, y, r)
                y -= row_h
        if not rows:
            pdf.text(MARGIN + 4, top - 22, "(no items yet)", 9, color=STEEL)

    i = 0
    while True:
        top = pdf.y
        full = max(1, int((top - 22 - MARGIN) // row_h))
        last = int((top - 22 - MARGIN - footer_h) // row_h)
        remaining = len(rows) - i
        if remaining <= 2 * max(last, 0):
            n_left = math.ceil(remaining / 2)
            left, right = rows[i:i + n_left], rows[i + n_left:]
            if len(left) > 1 and left[-1].get("kind") == "section" and right:
                left, right = left[:-1], [left[-1]] + right
            draw_cols(top, [left, right])
            pdf.y = top - 22 - row_h * max(len(left), len(right), 1) - 10
            break
        left = take(i, full)
        i += len(left)
        right = take(i, full)
        i += len(right)
        draw_cols(top, [left, right])
        pdf.new_page()
    # sign-off lines, then the blank Notes space
    pdf.need(footer_h)
    y = pdf.y - 6
    half = (W - 2 * MARGIN) / 2
    for k, who in enumerate(("Packed by", "Checked by")):
        x = MARGIN + k * half
        pdf.text(x, y, who, 9.5, bold=True)
        pdf.line(x + 62, y - 2, x + half - 92, y - 2, color=CHARCOAL)
        pdf.text(x + half - 86, y, "Date", 9.5, bold=True)
        pdf.line(x + half - 58, y - 2, x + half - 12, y - 2, color=CHARCOAL)
    y -= 22
    nh = max(70, min(110, y - MARGIN))
    _box(pdf, MARGIN, y - nh, W - 2 * MARGIN, nh)
    pdf.text(MARGIN + 8, y - 14, "NOTES", 9, bold=True, color=STEEL)
    pdf.save(path)


# ----------------------------------------------------------------------
# 0.3.21: Daily Pull Sheet, the blank form to print. The chef's pre-filled high-cost items
# come first (Location, Item, Unit), then empty lines to write in. No prices anywhere.
PULL_COLS = (("#", 0), ("Station", 22), ("Location", 94), ("Item", 170), ("Unit", 332),
             ("Qty Pulled", 374), ("Qty Returned", 434), ("Initials", 502))
PULL_COLS_W = 532                      # the column plan above is for this width (Letter)
PULL_NOTES = ("Qty Returned = what came back to storage at the end of the shift.",
              "House-made items: write T in Station if it is a transfer.",
              "Staff meal: write SM in Station.")


def pull_sheet_pdf(db, path, size=None):
    """The printed Daily Pull Sheet: header (Date, Shift AM / PM, Pulled by, Checked by),
    24 lines (pre-filled ones first), and short notes. A log only; no prices."""
    from . import pulls
    p = PDF(size or db.page_size())
    PW = p.size[0]
    L, R = 40, PW - 40
    k = (R - L) / PULL_COLS_W
    xs = [L + off * k for _t, off in PULL_COLS] + [R]
    ink = (0.4, 0.4, 0.4)
    name = db.restaurant_name()
    if name:
        p.text(L, p.y, name, 11, color=STEEL)
        p.y -= 22
    p.text(L, p.y, "Daily Pull Sheet", 20, bold=True)
    p.text(R, p.y, "Storeroom items only. No prices.", 9, color=STEEL, align="right")
    p.y -= 24
    y = p.y
    mid = L + (R - L) * 0.62
    p.text(L, y, "Date:", 11, bold=True)
    p.line(L + 36, y - 3, L + 150, y - 3, color=ink)
    p.text(L + 170, y, "Shift:", 11, bold=True)
    for i, s in enumerate(pulls.SHIFTS):
        bx = L + 212 + i * 52
        p.ops.append(b"0.3 0.3 0.3 RG 0.8 w %.2f %.2f 10 10 re S" % (bx, y - 2))
        p.text(bx + 15, y, s, 11)
    p.text(mid, y, "Pulled by:", 11, bold=True)
    p.line(mid + 62, y - 3, R, y - 3, color=ink)
    y -= 24
    p.text(mid, y, "Checked by:", 11, bold=True)
    p.line(mid + 70, y - 3, R, y - 3, color=ink)
    p.text(L, y, "Pre-printed lines are filled in by the chef. Write the rest by hand.", 9,
           color=STEEL)
    p.y = y - 12
    p.line(L, p.y, R, p.y, color=CHARCOAL, width=1.2)
    p.y -= 16
    for (t, _off), x in zip(PULL_COLS, xs):
        p.text(x + 2, p.y, t, 9, bold=True, color=STEEL)
    p.y -= 6
    pre = db.pull_prefill_items()
    row_h = 23
    top = p.y
    for i in range(pulls.SHEET_LINES):
        yb = top - (i + 1) * row_h
        p.line(L, yb, R, yb, color=RULE, width=0.6)
        ty = yb + 7
        p.text(xs[0] + 16, ty, str(i + 1), 9, color=STEEL, align="right")
        if i < len(pre):
            item = pre[i]
            desc = item["description"]
            room = xs[4] - xs[3] - 6
            while text_width(desc, 10.5, bold=True) > room and len(desc) > 4:
                desc = desc[:-1]
            p.text(xs[2] + 2, ty, item["area"], 10.5)
            p.text(xs[3] + 2, ty, desc, 10.5, bold=True)
            p.text(xs[4] + 2, ty, item["unit"] or "", 10.5)
        else:
            for a, b in ((xs[5], xs[6]), (xs[6], xs[7]), (xs[7], xs[8])):
                p.line(a + 2, yb + 5, b - 2, yb + 5, color=(0.62, 0.65, 0.68), width=0.5)
    bottom = top - pulls.SHEET_LINES * row_h
    p.line(L, top, R, top, color=CHARCOAL, width=0.9)
    p.line(L, bottom, R, bottom, color=CHARCOAL, width=0.9)
    for x in xs:
        p.line(x, top, x, bottom, color=RULE, width=0.6)
    fy = bottom - 18
    for n, note in enumerate(PULL_NOTES):
        p.text(L, fy - 12 * n, note, 8.5, color=STEEL)
    p.text(R, fy - 24, "Log only. Does not change Inventory on hand.", 8.5, color=STEEL,
           align="right")
    p.y = fy - 36
    p.save(path)
    return path


def client_menu_pdf(db, sheet, path, size=None):
    """0.3.27: Takeaway Catering Menu sheet for clients shopping around.

    Lists each menu block with its dishes, smaller per-serving macros on the right, and
    Price per person at the bottom. Never prints recipes, costs, or incomplete/partial
    macros: any dish whose nutrition is incomplete or unlinked prints with blank macros.
    """
    from . import catering
    sheet = sheet or {}
    data = sheet.get("data") if isinstance(sheet.get("data"), dict) else {}
    menus = list(data.get("menus") or [])
    cur = db.currency() or "$"

    pdf = PDF(size or db.page_size())
    W, H = pdf.size
    _business_header(pdf, db, "Catering Menu", "Macros per serving")

    # Right-side compact macro columns; dish description gets the wide left space.
    macro_cols = [
        ("Calories", 48),
        ("Protein", 40),
        ("Fat", 36),
        ("Carbs", 38),
        ("Sodium", 46),
    ]
    macro_total_w = sum(w for _, w in macro_cols)
    right_edge = W - MARGIN - 6
    col_rights = []
    cx = right_edge
    for label, w in reversed(macro_cols):
        col_rights.append((label, cx))
        cx -= w
    col_rights.reverse()

    desc_x = MARGIN + 8
    desc_w = (right_edge - macro_total_w) - desc_x - 14
    bar_bg = (0.90, 0.91, 0.93)
    stripe_bg = (0.965, 0.97, 0.975)
    thin_rule = (0.84, 0.85, 0.87)

    def draw_menu_header(title):
        bar_h = 22
        top = pdf.y
        pdf.rect(MARGIN, top - bar_h + 6, W - 2 * MARGIN, bar_h, bar_bg)
        pdf.text(desc_x, top - 9, _fit(title, 11.5, desc_w + 10, bold=True),
                 11.5, bold=True, color=CHARCOAL)
        for label, rx in col_rights:
            pdf.text(rx, top - 8, label, 7.2, bold=True, color=STEEL, align="right")
        pdf.y = top - bar_h

    if not menus:
        pdf.text(desc_x, pdf.y - 4, "(no menus yet)", 10, color=STEEL)
        pdf.y -= 24

    for m_idx, menu in enumerate(menus):
        m_name = (menu.get("name") or "").strip() or f"Menu {m_idx + 1}"
        dishes = list(menu.get("dishes") or [])
        # Keep the menu header with at least its first dish (or price row)
        first_h = 22
        if dishes:
            first_lines = wrap(dishes[0].get("text") or "", 10, desc_w)
            first_h = max(1, len(first_lines)) * 13.5 + 11
        pdf.need(22 + first_h + 12)
        draw_menu_header(m_name)

        if not dishes:
            pdf.y -= 14
            pdf.text(desc_x, pdf.y, "(no dishes yet)", 9.5, color=STEEL)
            pdf.y -= 10
        else:
            for d_idx, dish in enumerate(dishes):
                text = (dish.get("text") or "").strip()
                lines = wrap(text, 10, desc_w) if text else [""]
                row_h = max(1, len(lines)) * 13.5 + 10
                if pdf.y - row_h < MARGIN + 24:
                    pdf.new_page()
                    draw_menu_header(f"{m_name} (cont.)")
                row_top = pdf.y
                if d_idx % 2 == 1:
                    pdf.rect(MARGIN, row_top - row_h, W - 2 * MARGIN, row_h, stripe_bg)
                first_y = row_top - 13.5
                for n, ln in enumerate(lines):
                    pdf.text(desc_x, first_y - n * 13.5, ln, 10, color=CHARCOAL)
                info = catering.client_menu_dish_nutrition(db, dish)
                for (_, rx), val in zip(col_rights, info["print_cells"]):
                    if val:
                        pdf.text(rx, first_y, val, 7.5, color=CHARCOAL, align="right")
                pdf.y = row_top - row_h

        # Menu footer rule + Price per person
        pdf.need(32)
        pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y, color=thin_rule, width=0.6)
        pdf.y -= 16
        price = menu.get("price")
        if price not in (None, ""):
            price_str = rules.format_money(float(price), cur)
            pdf.text(right_edge, pdf.y, price_str, 11.5, bold=True, color=CHARCOAL, align="right")
            label_x = right_edge - max(66, text_width(price_str, 11.5, bold=True) + 22)
            pdf.text(label_x, pdf.y, "Price per person", 10, bold=True, color=CHARCOAL,
                     align="right")
            pdf.y -= 24
        else:
            pdf.y -= 14

    # Bottom note (no incomplete/asterisk footnote on the client printout)
    pdf.need(28)
    pdf.y -= 2
    pdf.line(MARGIN, pdf.y, W - MARGIN, pdf.y, color=thin_rule, width=0.6)
    pdf.y -= 14
    pdf.text(MARGIN, pdf.y, "Macros are per serving. Prices are per person.", 8, color=STEEL)
    pdf.save(path)
    return path


# ---- 0.3.31: Contacts phone list -----------------------------------------------------------
def phone_list_pdf(db, path, size=None):
    """The printed Contacts phone list for the office wall: Pinned first, then Vendors (by
    company), Supervisors, Staff, Service and Other (by name). Account numbers and notes
    are left off, because the page hangs on a wall."""
    from . import contacts, rules
    p = PDF(size or db.page_size())
    W = p.size[0]
    L, R = MARGIN, W - MARGIN
    rows = db.list_contacts()
    groups = contacts.groups(rows)
    _header(p, db, "Phone List", f"{_today()}   \u00b7   {len(rows)} contact"
                                 f"{'' if len(rows) == 1 else 's'}")
    cols = [("name", L, 130), ("company", L + 134, 120), ("phone", L + 258, 90),
            ("email", L + 352, R - (L + 352))]

    def heads(group):
        first = "Company" if group == "Vendors" else "Name"
        second = "Contact" if group == "Vendors" else "Company / role"
        for (k, x, w), t in zip(cols, (first, second, "Phone", "Email")):
            p.text(x, p.y, t, 9, bold=True, color=STEEL)
        p.y -= 6
        p.line(L, p.y, R, p.y)
        p.y -= 14

    if not rows:
        p.text(L, p.y, "No contacts yet. Add them in Inventory > Tools > Contacts.", 10,
               color=STEEL)
    for group, cs in groups:
        if p.y - 60 < MARGIN:
            p.new_page()
        p.text(L, p.y, group, 12, bold=True)
        p.y -= 18
        heads(group)
        for c in cs:
            a, b = c["name"], c["company_role"]
            if group == "Vendors" and c["company_role"]:
                a, b = c["company_role"], c["name"]
            mark = contacts.PIN_MARK + " " if group == contacts.PINNED_TITLE else ""
            cells = [_cell(mark + a, 10, cols[0][2] - 6), _cell(b, 10, cols[1][2] - 6),
                     _cell(c["phone"] or contacts.DASH, 10, cols[2][2] - 6),
                     _cell(c["email"], 10, cols[3][2])]
            extra = ""
            if c["type"] == "Vendor":
                bits = []
                if contacts.days_text(c["order_days"]):
                    bits.append("Order " + contacts.days_text(c["order_days"]))
                if contacts.days_text(c["delivery_days"]):
                    bits.append("Delivery " + contacts.days_text(c["delivery_days"]))
                if c["order_cutoff"]:
                    bits.append("Cutoff " + c["order_cutoff"])
                if c["minimum_order"] is not None:
                    bits.append("Minimum " + rules.format_money(c["minimum_order"],
                                                                 db.currency()))
                extra = "   \u00b7   ".join(bits)
            extra_lines = _cell(extra, 9, R - L - 12) if extra else []
            h = max(len(x) for x in cells) * 12 + len(extra_lines) * 11 + 6
            if p.y - h < MARGIN:
                p.new_page()
                p.text(L, p.y, group + " (continued)", 12, bold=True)
                p.y -= 18
                heads(group)
            top = p.y
            for (k, x, w), lines in zip(cols, cells):
                y = top
                for ln in lines:
                    p.text(x, y, ln, 10)
                    y -= 12
            y = top - max(len(x) for x in cells) * 12
            for ln in extra_lines:
                p.text(L + 12, y, ln, 9, color=STEEL)
                y -= 11
            p.y = top - h + 6
            p.line(L, p.y + 8, R, p.y + 8, width=0.3)
            p.y -= 6
        p.y -= 10
    p.save(path)
    return path
