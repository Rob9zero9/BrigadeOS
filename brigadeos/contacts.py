# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.31: Contacts (Inventory > Tools > Contacts...).

One list for everybody the kitchen calls: vendors, supervisors, staff, service companies
(repair, hood cleaning, pest control) and others. Every contact has a name, a type, a
company, a job title, phone, email and notes. Vendors also keep an account number, order days,
delivery days, an order cutoff time and a minimum order.

The list is grouped by type, A to Z inside each group (vendors by company, the others by
name). A pinned contact moves to a Pinned group at the very top and shows only there.
Contacts stay in the local data file, so every backup has them. Nothing here changes an
item's Vendor or a Purchase Log vendor name.
"""
import json
import math

from .ui_common import parse_number

TYPES = ["Vendor", "Supervisor", "Staff", "Service", "Other"]
GROUP_TITLES = {"Vendor": "Vendors", "Supervisor": "Supervisors", "Staff": "Staff",
                "Service": "Service", "Other": "Other"}
PINNED_TITLE = "Pinned"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
PIN_MARK = "\u2022"          # a bullet: in every Tk font on Windows, Mac and Linux
DASH = "\u2014"
TEXT_FIELDS = ("name", "company", "job_title", "phone", "email", "notes", "account_number",
               "order_cutoff")


def squash(text):
    """Trim and squeeze spaces, for comparing names."""
    return " ".join(str(text or "").split())


def same_text(a, b):
    return squash(a).casefold() == squash(b).casefold()


def days_list(value):
    """Saved days (a JSON list, or a list) -> weekday codes in Monday to Sunday order."""
    if isinstance(value, str):
        try:
            value = json.loads(value or "[]")
        except ValueError:
            value = []
    value = value or []
    return [d for d in DAYS if d in value]


def days_text(value):
    return ", ".join(days_list(value))


def clean_contact(data):
    """Check one contact. Raises a plain ValueError. Returns the row to save."""
    row = {}
    for k in TEXT_FIELDS:
        v = data.get(k)
        row[k] = "" if v is None else str(v).strip()
    for k in ("name", "company", "job_title", "phone", "email", "account_number", "order_cutoff"):
        row[k] = squash(row[k])
    typ = squash(data.get("type"))
    match = [t for t in TYPES if t.casefold() == typ.casefold()]
    if not match:
        if not row["name"]:
            raise ValueError("Please type the contact name.")
        raise ValueError("Pick a type: Vendor, Supervisor, Staff, Service or Other.")
    row["type"] = match[0]
    # A vendor can be just a company with no rep: the list then shows the company as Name.
    if not row["name"] and not (row["type"] == "Vendor" and row["company"]):
        raise ValueError("Please type the contact name.")
    email = row["email"]
    if email:
        parts = email.split("@")
        if len(parts) != 2 or not parts[0] or "." not in parts[1] \
                or parts[1].startswith(".") or parts[1].endswith(".") or " " in email:
            raise ValueError("That email does not look right. Type it like "
                             "a name, an @ and the mail service. Or leave it blank.")
    row["pinned"] = 1 if data.get("pinned") else 0
    row["order_days"] = json.dumps(days_list(data.get("order_days")))
    row["delivery_days"] = json.dumps(days_list(data.get("delivery_days")))
    m = data.get("minimum_order")
    if m is None or (isinstance(m, str) and not m.strip()):
        row["minimum_order"] = None
    else:
        try:
            m = parse_number(m) if isinstance(m, str) else float(m)
        except (TypeError, ValueError):
            raise ValueError("The minimum order must be a number, like 75.00, or blank.")
        if not math.isfinite(m):
            raise ValueError("The minimum order must be a number, like 75.00, or blank.")
        if m < 0:
            raise ValueError("The minimum order cannot be less than 0.")
        row["minimum_order"] = m
    return row


def display_name(c):
    """The Name shown in the list: the person's name, or for a vendor with no rep name,
    the company."""
    return squash(c.get("name")) or squash(c.get("company"))


def sort_key_name(c):
    return (display_name(c).casefold(), squash(c["company"]).casefold(), c["id"])


def vendor_sort_name(c):
    """Vendors go by company; a vendor with no company goes by its name."""
    return squash(c["company"]) or squash(c["name"])


def sort_key_vendor(c):
    return (vendor_sort_name(c).casefold(), display_name(c).casefold(), c["id"])


def groups(rows, query=""):
    """[(group title, [contacts])] in screen order: Pinned first, then each type.
    A pinned contact shows only in Pinned. Empty groups are left out. query keeps the
    contacts that have those words in any field."""
    q = squash(query).casefold()
    if q:
        def hit(c):
            text = " ".join(str(c.get(k) or "") for k in (
                "name", "type", "company", "job_title", "phone", "email", "notes",
                "account_number")).casefold()
            return all(w in text for w in q.split())
        rows = [c for c in rows if hit(c)]
    out = []
    pinned = sorted((c for c in rows if c["pinned"]), key=sort_key_name)
    if pinned:
        out.append((PINNED_TITLE, pinned))
    for t in TYPES:
        members = [c for c in rows if c["type"] == t and not c["pinned"]]
        members.sort(key=sort_key_vendor if t == "Vendor" else sort_key_name)
        if members:
            out.append((GROUP_TITLES[t], members))
    return out


def vendor_names(c):
    """The names a vendor contact may be known by on items and the Purchase Log."""
    names = []
    for n in (c.get("company"), c.get("name")):
        n = squash(n)
        if n and not any(same_text(n, x) for x in names):
            names.append(n)
    return names
