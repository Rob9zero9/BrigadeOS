# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.6: one Title Case rule for every label and column header (no GUI code here).

Each word starts with a capital letter ("Unit cost" -> "Unit Cost"). Small joining words
(a, and, of, per, or ...) stay lower case unless they are the first or last word. Words that
already have a capital inside them (COGS, EP, BrigadeOS) and units (g, kg, ml, oz, lb) are
left exactly as typed, so "Cost per kg" stays readable."""
import re

SMALL = {"a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "per", "the",
         "to", "vs", "with", "from", "into"}
KEEP = {"g", "kg", "oz", "lb", "ml", "mL", "L", "gal", "qt", "pt", "fl", "tsp", "tbsp",
        "btl", "e.g.", "x"}


def _cap(word):
    """Capitalize one word, and each part of a hyphenated word (Q-factor -> Q-Factor)."""
    return "-".join((p[:1].upper() + p[1:]) if p and p[:1].islower() else p
                    for p in word.split("-"))


def title_case(text):
    """'Main item' -> 'Main Item'; 'Price per unit' -> 'Price per Unit';
    'Gross Profit (suggested)' -> 'Gross Profit (Suggested)'; 'COGS %' stays 'COGS %'.
    A hint in brackets of 5 or more words is a sentence, so it is left as typed:
    'Main item (the ingredient you size the batch on)' -> 'Main Item (the ingredient...)'."""
    if not text:
        return text
    m = re.match(r"^(.*?)(\s*\(([^)]*)\).*)$", text, re.S)
    if m and m.group(1).strip() and len(m.group(3).split()) >= 5:
        return _title_words(m.group(1)) + m.group(2)
    return _title_words(text)


def _title_words(text):
    parts = re.split(r"(\s+)", text)
    words = [i for i, p in enumerate(parts) if p and not p.isspace()]
    out = list(parts)
    for n, i in enumerate(words):
        p = parts[i]
        lead = re.match(r"^[(\[\"'‹«]*", p).group(0)
        core = p[len(lead):]
        bare = core.rstrip(".,:;)]\"'»")
        tail = core[len(bare):]
        first_or_last = n == 0 or n == len(words) - 1 or lead
        if not bare or bare in KEEP:
            continue
        if any(ch.isupper() for ch in bare[1:]) or not bare[:1].isalpha():
            out[i] = lead + _cap(bare) + tail if bare[:1].islower() else p
            continue
        if bare.lower() in SMALL and not first_or_last:
            out[i] = lead + bare.lower() + tail
            continue
        out[i] = lead + _cap(bare) + tail
    return "".join(out)


def heading_width(title, char_px=8, pad=26, minimum=40):
    """Width in pixels a column needs so its header is never cut off ("Main Item").
    Used when no font is at hand (tests); the screens measure the real font."""
    return max(minimum, len(title) * char_px + pad)
