# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.23: Prime Cost & P&L engine (no GUI code here).

Single-column SHA601 P&L order:
  Sales -> Cost of Sales -> Gross Profit -> Labor -> PRIME COST ->
  Other Controllable Expenses -> Controllable Income ->
  Non-Controllable Expenses -> Operating Income -> Net Profit.

Week food cost (HOSP203 p. 259): Daily Pull Sheet storeroom pulls (excluding
Transfer and Staff Meal lines) + Direct Food Invoices, with optional manual override.
Month food cost (HOSP203 p. 252): Beginning Inventory + Food Purchases - Ending
Inventory - Staff/Comp Meals.
Quarter and Year views: read-only sums of the months in that quarter or fiscal year.
"""
import calendar
import datetime
import re

from . import costing, pulls, rules

DEFAULT_TARGETS = {
    "food_warn": 36.0,
    "food_red": 40.0,
    "bev_warn": 38.0,
    "bev_red": 42.0,
    "labor_warn": 28.0,
    "labor_red": 32.0,
    "prime_warn": 68.0,
    "prime_red": 72.0,
}

DEFAULT_BENEFITS_PCT = 10.0
DEFAULT_FY_START_MONTH = 1

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONTH_SHORT = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

STARTER_EXPENSES = {
    "other_controllable": [
        ("Direct Operating Expenses", [
            "China & Glassware",
            "Cleaning Supplies",
            "Paper Supplies",
            "Linen & Uniforms",
            "Waste Removal",
            "Kitchen Fuel",
        ]),
        ("Music & Entertainment", ["Music & Entertainment"]),
        ("Marketing", ["Advertising & Marketing"]),
        ("Utilities", ["Electricity, Gas & Water"]),
        ("Admin & General", ["Credit Card Fees", "POS & Office", "Licenses & Permits"]),
        ("Repairs & Maintenance", ["Equipment Repairs", "General Maintenance"]),
    ],
    "non_controllable": [
        ("Occupancy", ["Rent", "Property Tax & Insurance"]),
        ("Equipment & Depreciation", ["Equipment Leases", "Depreciation & Amortization"]),
    ],
}


# ---- Date, Week, Month, Quarter & Fiscal Year helpers -------------------------

def to_date(d):
    if isinstance(d, datetime.date):
        return d
    return datetime.date.fromisoformat(str(d).strip())


def week_bounds(day):
    """Return (sunday, saturday) for the Sun-Sat week containing day."""
    d = to_date(day)
    # Python weekday(): Mon=0 .. Sat=5, Sun=6
    days_since_sun = (d.weekday() + 1) % 7
    sun = d - datetime.timedelta(days=days_since_sun)
    sat = sun + datetime.timedelta(days=6)
    return sun, sat


def week_days(week_start):
    """Return list of 7 dates [Sun, Mon, Tue, Wed, Thu, Fri, Sat]."""
    sun, _ = week_bounds(week_start)
    return [sun + datetime.timedelta(days=i) for i in range(7)]


def month_bounds(year, month):
    last = calendar.monthrange(year, month)[1]
    return datetime.date(year, month, 1), datetime.date(year, month, last)


def month_key(year, month):
    return f"{year:04d}-{month:02d}"


def parse_month_key(mk):
    y, m = str(mk).split("-")
    return int(y), int(m)


def prev_month(year, month):
    return (year - 1, 12) if month == 1 else (year, month - 1)


def next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)


def fiscal_year_for_month(year, month, fy_start_month=1):
    """Return integer fiscal year (e.g. 2027 for Oct 2026 when FY starts Oct)."""
    fy_start = max(1, min(12, int(fy_start_month or 1)))
    if fy_start == 1:
        return year
    return year + 1 if month >= fy_start else year


def fiscal_year_months(fy, fy_start_month=1):
    """Return the 12 (year, month) tuples for fiscal year fy in order."""
    fy_start = max(1, min(12, int(fy_start_month or 1)))
    start_year = fy if fy_start == 1 else fy - 1
    out = []
    y, m = start_year, fy_start
    for _ in range(12):
        out.append((y, m))
        y, m = next_month(y, m)
    return out


def quarter_months(fy, q, fy_start_month=1):
    """Return the 3 (year, month) tuples for quarter q (1..4) of fiscal year fy."""
    q = max(1, min(4, int(q)))
    months = fiscal_year_months(fy, fy_start_month)
    return months[(q - 1) * 3 : q * 3]


def quarter_for_month(year, month, fy_start_month=1):
    """Return (fy, q) where q is 1..4."""
    fy = fiscal_year_for_month(year, month, fy_start_month)
    months = fiscal_year_months(fy, fy_start_month)
    idx = months.index((year, month))
    return fy, (idx // 3) + 1


def fy_code(fy):
    return f"FY{fy % 100:02d}"


def format_week_label(week_start):
    sun, sat = week_bounds(week_start)
    if sun.year == sat.year:
        return (f"Week of {MONTH_SHORT[sun.month - 1]} {sun.day} - "
                f"{MONTH_SHORT[sat.month - 1]} {sat.day}, {sat.year}")
    return (f"Week of {MONTH_SHORT[sun.month - 1]} {sun.day}, {sun.year} - "
            f"{MONTH_SHORT[sat.month - 1]} {sat.day}, {sat.year}")


def format_month_label(year, month):
    return f"{MONTH_SHORT[month - 1]} {year}"


def format_month_full_label(year, month):
    return f"{MONTH_NAMES[month - 1]} {year}"


def format_quarter_label(fy, q, fy_start_month=1):
    ms = quarter_months(fy, q, fy_start_month)
    (y1, m1), (y3, m3) = ms[0], ms[-1]
    if y1 == y3:
        span = f"{MONTH_SHORT[m1 - 1]} - {MONTH_SHORT[m3 - 1]} {y3}"
    else:
        span = f"{MONTH_SHORT[m1 - 1]} {y1} - {MONTH_SHORT[m3 - 1]} {y3}"
    return f"{fy_code(fy)} Q{q} ({span})"


def format_year_label(fy, fy_start_month=1):
    ms = fiscal_year_months(fy, fy_start_month)
    (y1, m1), (y12, m12) = ms[0], ms[-1]
    if y1 == y12:
        span = f"{MONTH_SHORT[m1 - 1]} - {MONTH_SHORT[m12 - 1]} {y12}"
    else:
        span = f"{MONTH_SHORT[m1 - 1]} {y1} - {MONTH_SHORT[m12 - 1]} {y12}"
    return f"{fy_code(fy)} ({span})"


# ---- Shift text parsing -------------------------------------------------------

_TIME_RE = re.compile(
    r"^\s*(\d{1,2})(?::(\d{2}))?\s*(a|am|p|pm)?\s*(?:-|to)\s*"
    r"(\d{1,2})(?::(\d{2}))?\s*(a|am|p|pm)?\s*$",
    re.IGNORECASE,
)


def _to_minutes(hour, minute, mer):
    h = int(hour)
    m = int(minute or 0)
    if not (0 <= m < 60):
        raise ValueError("Minutes must be 00-59.")
    if mer:
        mer = mer.lower()
        if not (1 <= h <= 12):
            raise ValueError("12-hour clock hours must be 1-12.")
        if mer.startswith("a"):
            h = 0 if h == 12 else h
        else:
            h = 12 if h == 12 else h + 12
    else:
        if not (0 <= h <= 24):
            raise ValueError("Hour must be 0-24.")
    return h * 60 + m


def parse_shift_hours(text):
    """Parse kitchen shift text into hours.
    Accepts: '', 'Off', '-', '8', '7.5', '8a-4p', '10:30a-6:30p', '14:00-22:00', '6p-2a'.
    0.3.24: a plain range with no a/p on either side, both hours 1-12, whose end is not
    later than its start (8-4, 7-4, 9-5, 10-6, 11-7) is read as a daytime shift that ends
    in the afternoon/evening: 8-4 = 8 hrs, 7-4 = 9 hrs. 24-hour overnight ranges such as
    22:00-06:00 or 22-6 still roll over midnight (8 hrs), and 6p-2a = 8 hrs.
    The separator must be '-' or 'to', so typos like 8t-4p or 8a-4o are refused.
    """
    s = (text or "").strip()
    if not s or s.lower() in ("off", "-", "x", "none", "0", "0h", "0.0"):
        return 0.0
    num_s = re.sub(r"\s*(hrs?|h)$", "", s, flags=re.IGNORECASE)
    try:
        v = float(num_s)
        if v < 0 or v > 24:
            raise ValueError("Hours for one day must be between 0 and 24.")
        return round(v, 2)
    except ValueError:
        pass

    m = _TIME_RE.match(s)
    if not m:
        raise ValueError(f"Could not read shift '{text}'. Use hours like 8 or a range like 8a-4p.")
    h1, min1, mer1, h2, min2, mer2 = m.groups()
    t1 = _to_minutes(h1, min1, mer1)
    t2 = _to_minutes(h2, min2, mer2)
    diff = t2 - t1
    if diff <= 0:
        plain_12h = (not mer1 and not mer2 and 1 <= int(h1) <= 12 and 1 <= int(h2) <= 12)
        diff += 12 * 60 if plain_12h else 24 * 60
    return round(diff / 60.0, 2)


# ---- Target flags & percentages -----------------------------------------------

def pct_of(part, total_sales):
    """All P&L percentages = line / Total Sales * 100. None when Total Sales == 0."""
    if not total_sales or abs(total_sales) < 1e-9:
        return None
    return (part / total_sales) * 100.0


def target_status(pct, warn, red):
    """Return None (within target), 'warn' (yellow), or 'red'.
    Colors appear ONLY when out of tolerance."""
    if pct is None:
        return None
    if pct > red:
        return "red"
    if pct > warn:
        return "warn"
    return None


def fmt_pct(pct):
    if pct is None:
        return "-"
    return f"{pct:.1f}%"


# ---- Inventory valuation & Daily Pull Sheet integration -----------------------

def _item_unit_cost(db, item, unit_name):
    """Return cost for 1 unit_name of item, or None if uncosted."""
    from . import units as _units
    try:
        dim, per_base = costing.item_cost_per_base(db, item)
    except (costing.CostError, _units.UnitError, ValueError, TypeError):
        return None
    # Note: item_cost_per_base is EP cost; for inventory/pull valuation at AP, undo yield_pct
    yield_frac = (item.get("yield_pct") or 100.0) / 100.0
    ap_per_base = per_base * yield_frac
    u = (unit_name or item.get("unit") or "").strip()
    if not u:
        return None
    try:
        u_dim, base_qty = _units.to_base(1.0, u, item.get("pack_count"))
        if u_dim == dim:
            return ap_per_base * base_qty
    except (_units.UnitError, ValueError):
        pass
    # Handle case/pack unit via costing.pack_tiers
    tiers = costing.pack_tiers(item)
    if tiers and u == tiers.get("outer_unit") and item.get("price") is not None:
        pc = item.get("pack_count") or 1.0
        return float(item["price"]) / pc
    return None


def live_inventory_valuation(db):
    """Current inventory value from items (on_hand x unit cost).
    Food areas: Dry, Cold, Freezer, House-Made. Beverage area: Bar. Chemical skipped."""
    food_val = 0.0
    bev_val = 0.0
    for item in db.list_items():
        area = item.get("area")
        if area == "Chemical":
            continue
        oh = item.get("on_hand") or 0.0
        if oh <= 0:
            continue
        uc = _item_unit_cost(db, item, item.get("unit") or "")
        if uc is None:
            continue
        val = oh * uc
        if area == "Bar":
            bev_val += val
        else:
            food_val += val
    return {"food_value": round(food_val, 2), "bev_value": round(bev_val, 2)}


def pull_sheet_food_cost(db, start_day, end_day):
    """Sum Daily Pull Sheet storeroom pulls for [start_day, end_day],
    EXCLUDING Transfer (is_transfer=1) and Staff Meal (is_staff_meal=1) lines."""
    s_day = to_date(start_day).isoformat()
    e_day = to_date(end_day).isoformat()
    rows = db.list_pull_lines_range(s_day, e_day)
    total = 0.0
    line_count = 0
    priced_count = 0
    unpriced_count = 0
    for row in rows:
        if row["is_transfer"] or row["is_staff_meal"]:
            continue
        net_qty = pulls.net(row)
        if net_qty is None or net_qty <= 0:
            continue
        line_count += 1
        item = db.get_item(row["item_id"]) if row.get("item_id") else None
        if not item or item.get("area") in ("Chemical", "Bar"):
            unpriced_count += 1
            continue
        uc = _item_unit_cost(db, item, row.get("unit") or item.get("unit") or "")
        if uc is None:
            unpriced_count += 1
            continue
        total += net_qty * uc
        priced_count += 1
    return {
        "total": round(total, 2),
        "line_count": line_count,
        "priced_count": priced_count,
        "unpriced_count": unpriced_count,
    }


# ---- Labor calculations (cross-month split by day) ----------------------------

def salaried_weekly_pay(emp):
    """Salaried weekly pay: monthly * 12 / 52, or annual / 52."""
    rate = float(emp.get("pay_rate") or 0.0)
    period = (emp.get("salary_period") or "month").lower()
    if period == "year":
        return rate / 52.0
    return (rate * 12.0) / 52.0


def compute_labor(db, start_day, end_day, include_inactive=False):
    """Compute labor for exact date range [start_day, end_day].
    - Hourly employees: summed per actual day in range (hours x hourly rate).
      Any Sun-Sat week crossing a month boundary is automatically split by day.
    - Salaried employees: weekly pay / 7 per day in range (exact weekly pay for 7 days,
      exact day-split across month boundaries).
    - Benefits = (Management + Staff) x benefits_pct / 100.
    """
    s_date = to_date(start_day)
    e_date = to_date(end_day)
    num_days = (e_date - s_date).days + 1
    if num_days <= 0:
        num_days = 0

    employees = db.list_pl_employees(active_only=not include_inactive)
    shifts = db.list_pl_shifts_range(s_date.isoformat(), e_date.isoformat())
    hours_by_emp = {}
    for sh in shifts:
        eid = sh["employee_id"]
        hours_by_emp[eid] = hours_by_emp.get(eid, 0.0) + float(sh["hours"] or 0.0)

    mgmt_total = 0.0
    staff_total = 0.0
    details = []
    for emp in employees:
        eid = emp["id"]
        hrs = round(hours_by_emp.get(eid, 0.0), 2)
        if emp["pay_type"] == "Salaried":
            wk_pay = salaried_weekly_pay(emp)
            pay = wk_pay * (num_days / 7.0)
        else:
            pay = hrs * float(emp["pay_rate"] or 0.0)
        pay = round(pay, 2)
        if emp["role_group"] == "Management":
            mgmt_total += pay
        else:
            staff_total += pay
        details.append({
            "employee_id": eid,
            "name": emp["name"],
            "position": emp["position"],
            "role_group": emp["role_group"],
            "pay_type": emp["pay_type"],
            "pay_rate": float(emp["pay_rate"] or 0.0),
            "salary_period": emp.get("salary_period") or "month",
            "hours": hrs,
            "pay": pay,
        })

    mgmt_total = round(mgmt_total, 2)
    staff_total = round(staff_total, 2)
    ben_pct = db.get_pl_benefits_pct()
    benefits = round((mgmt_total + staff_total) * (ben_pct / 100.0), 2)
    total_labor = round(mgmt_total + staff_total + benefits, 2)

    return {
        "management": mgmt_total,
        "staff": staff_total,
        "benefits": benefits,
        "benefits_pct": ben_pct,
        "total": total_labor,
        "details": details,
        "num_days": num_days,
    }


def format_pay_math(db, week_start, cur="$"):
    """Plain-English step-by-step math for the Pay Rates dialog."""
    sun, sat = week_bounds(week_start)
    lab = compute_labor(db, sun, sat)
    lines = [
        f"This week's labor ({MONTH_SHORT[sun.month - 1]} {sun.day} - "
        f"{MONTH_SHORT[sat.month - 1]} {sat.day}, {sat.year}) - show the math"
    ]

    mgmt_parts = []
    staff_parts = []
    for d in lab["details"]:
        if d["pay_type"] == "Salaried":
            rate_s = rules.format_money(d["pay_rate"], cur)
            pay_s = rules.format_money(d["pay"], cur)
            if d["salary_period"] == "year":
                expr = f"{d['name']}: {rate_s} / 52 = {pay_s}"
            else:
                expr = f"{d['name']}: {rate_s} x 12 / 52 = {pay_s}"
        else:
            rate_s = rules.format_money(d["pay_rate"], cur)
            pay_s = rules.format_money(d["pay"], cur)
            expr = f"{d['name']}: {d['hours']:g} hrs x {rate_s} = {pay_s}"
        if d["role_group"] == "Management":
            mgmt_parts.append(expr)
        else:
            staff_parts.append(expr)

    lines.append("")
    lines.append(f"Management ({rules.format_money(lab['management'], cur)}):")
    lines.append("  " + (";  ".join(mgmt_parts) if mgmt_parts else "No management employees yet."))

    lines.append(f"Staff / Hourly ({rules.format_money(lab['staff'], cur)}):")
    lines.append("  " + (";  ".join(staff_parts) if staff_parts else "No staff employees yet."))

    sub = lab["management"] + lab["staff"]
    lines.append(
        f"Payroll Taxes & Benefits ({lab['benefits_pct']:g}%):  "
        f"({rules.format_money(lab['management'], cur)} + {rules.format_money(lab['staff'], cur)}) "
        f"x {lab['benefits_pct']:g}% = {rules.format_money(lab['benefits'], cur)}"
    )
    lines.append(
        f"Total Week Labor:  {rules.format_money(sub, cur)} + "
        f"{rules.format_money(lab['benefits'], cur)} = {rules.format_money(lab['total'], cur)}"
    )
    return "\n".join(lines)


# ---- P&L Computation: Week, Month, Quarter, Year ------------------------------

def _assemble_report(
    period_type,
    period_label,
    date_range_label,
    food_sales,
    bev_sales,
    food_cost,
    bev_cost,
    food_cost_note,
    labor,
    other_groups,
    non_ctrl_groups,
    targets,
    editable_month_key=None,
    quarters=None,
):
    food_sales = round(food_sales, 2)
    bev_sales = round(bev_sales, 2)
    total_sales = round(food_sales + bev_sales, 2)

    food_cost = round(food_cost, 2)
    bev_cost = round(bev_cost, 2)
    total_cos = round(food_cost + bev_cost, 2)

    gross_profit = round(total_sales - total_cos, 2)
    labor_total = round(labor["total"], 2)
    prime_cost = round(total_cos + labor_total, 2)

    other_total = round(sum(g["total"] for g in other_groups), 2)
    controllable_income = round(gross_profit - labor_total - other_total, 2)

    non_ctrl_total = round(sum(g["total"] for g in non_ctrl_groups), 2)
    operating_income = round(controllable_income - non_ctrl_total, 2)
    net_profit = operating_income

    food_cost_pct = pct_of(food_cost, total_sales)
    bev_cost_pct = pct_of(bev_cost, total_sales)
    total_cos_pct = pct_of(total_cos, total_sales)
    labor_pct = pct_of(labor_total, total_sales)
    prime_pct = pct_of(prime_cost, total_sales)

    flags = {
        "food_cost": target_status(food_cost_pct, targets["food_warn"], targets["food_red"]),
        "bev_cost": target_status(bev_cost_pct, targets["bev_warn"], targets["bev_red"]),
        "labor": target_status(labor_pct, targets["labor_warn"], targets["labor_red"]),
        "prime_cost": target_status(prime_pct, targets["prime_warn"], targets["prime_red"]),
    }

    return {
        "period_type": period_type,
        "period_label": period_label,
        "date_range_label": date_range_label,
        "editable_month_key": editable_month_key,
        "sales": {
            "food": food_sales,
            "food_pct": pct_of(food_sales, total_sales),
            "bev": bev_sales,
            "bev_pct": pct_of(bev_sales, total_sales),
            "total": total_sales,
            "total_pct": 100.0 if total_sales else None,
        },
        "cost_of_sales": {
            "food": food_cost,
            "food_pct": food_cost_pct,
            "bev": bev_cost,
            "bev_pct": bev_cost_pct,
            "total": total_cos,
            "total_pct": total_cos_pct,
            "note": food_cost_note,
        },
        "gross_profit": {
            "total": gross_profit,
            "pct": pct_of(gross_profit, total_sales),
        },
        "labor": {
            "management": labor["management"],
            "management_pct": pct_of(labor["management"], total_sales),
            "staff": labor["staff"],
            "staff_pct": pct_of(labor["staff"], total_sales),
            "benefits": labor["benefits"],
            "benefits_pct_rate": labor["benefits_pct"],
            "benefits_pct": pct_of(labor["benefits"], total_sales),
            "total": labor_total,
            "total_pct": labor_pct,
        },
        "prime_cost": {
            "total": prime_cost,
            "pct": prime_pct,
        },
        "other_controllable": {
            "groups": other_groups,
            "total": other_total,
            "pct": pct_of(other_total, total_sales),
        },
        "controllable_income": {
            "total": controllable_income,
            "pct": pct_of(controllable_income, total_sales),
        },
        "non_controllable": {
            "groups": non_ctrl_groups,
            "total": non_ctrl_total,
            "pct": pct_of(non_ctrl_total, total_sales),
        },
        "operating_income": {
            "total": operating_income,
            "pct": pct_of(operating_income, total_sales),
        },
        "net_profit": {
            "total": net_profit,
            "pct": pct_of(net_profit, total_sales),
        },
        "flags": flags,
        "targets": targets,
        "quarters": quarters or [],
    }


def _expense_groups_for_month(db, section, mk, total_sales):
    groups = db.list_pl_expense_groups(section, mk)
    out = []
    for g in groups:
        lines = []
        g_total = 0.0
        for ln in g["lines"]:
            amt = round(float(ln["amount"] or 0.0), 2)
            g_total += amt
            lines.append({
                "id": ln["id"],
                "name": ln["name"],
                "amount": amt,
                "pct": pct_of(amt, total_sales),
            })
        g_total = round(g_total, 2)
        out.append({
            "id": g["id"],
            "name": g["name"],
            "lines": lines,
            "total": g_total,
            "pct": pct_of(g_total, total_sales),
        })
    return out


def purchases_for_range(db, start_day, end_day):
    """0.3.24: food and beverage purchases for [start_day, end_day].
    Purchase Log rows plus any 0.3.23 daily invoice totals still in pl_daily_sales
    (those are moved into the Purchase Log when the database opens, but counting them
    here too keeps older callers and data safe, with no double counting after the move).
    """
    s_iso = to_date(start_day).isoformat()
    e_iso = to_date(end_day).isoformat()
    log = db.sum_pl_purchases(s_iso, e_iso)
    legacy = db.sum_pl_daily_sales(s_iso, e_iso)
    food_direct = round(log["food_direct"] + legacy["direct_food_invoices"], 2)
    food_storeroom = round(log["food_storeroom"], 2)
    return {
        "food_direct": food_direct,
        "food_storeroom": food_storeroom,
        "food_all": round(food_direct + food_storeroom, 2),
        "beverage": round(log["beverage"] + legacy["bev_invoices"], 2),
        "legacy_food": legacy["direct_food_invoices"],
        "legacy_bev": legacy["bev_invoices"],
    }


def compute_week_pl(db, week_start):
    """Compute P&L for one Sun-Sat week.
    Food cost (HOSP203 p. 259): Daily Pull Sheet pulls (excl. Transfer & Staff Meal)
    + Food - Direct purchases (Purchase Log, plus any 0.3.23 Direct Food Invoices),
    or manual override if set. Food - Storeroom purchases are NOT added to the Week.
    Beverage cost: Beverage purchases.
    """
    sun, sat = week_bounds(week_start)
    s_iso, e_iso = sun.isoformat(), sat.isoformat()
    daily = db.sum_pl_daily_sales(s_iso, e_iso)
    meta = db.get_pl_week_meta(s_iso)
    buy = purchases_for_range(db, sun, sat)

    pulls_info = pull_sheet_food_cost(db, sun, sat)
    if meta["food_cost_override"] is not None:
        food_cost = float(meta["food_cost_override"])
        food_note = "Week food cost: manual override entered in Sales & Purchases."
    else:
        food_cost = round(pulls_info["total"] + buy["food_direct"], 2)
        food_note = (
            f"Week food cost: Daily Pull Sheet ({pulls_info['priced_count']} priced pulls, "
            f"excl. transfers & staff meals) + Food Purchases (Direct)."
        )

    bev_cost = round(buy["beverage"], 2)
    labor = compute_labor(db, sun, sat)
    targets = db.get_pl_targets()

    return _assemble_report(
        period_type="week",
        period_label=format_week_label(sun),
        date_range_label=f"{s_iso} to {e_iso}",
        food_sales=daily["food_sales"],
        bev_sales=daily["bev_sales"],
        food_cost=food_cost,
        bev_cost=bev_cost,
        food_cost_note=food_note,
        labor=labor,
        other_groups=[],
        non_ctrl_groups=[],
        targets=targets,
        editable_month_key=None,
    )


def resolve_month_inventory(db, year, month):
    """Resolve beginning and ending food/bev inventory for a month.
    Uses saved pl_month_meta values first; falls back to Inventory Count snapshots
    (and live Inventory Count valuation for the current month if no snapshot yet).
    """
    mk = month_key(year, month)
    meta = db.get_pl_month_meta(mk)
    py, pm = prev_month(year, month)
    prev_mk = month_key(py, pm)
    prev_meta = db.get_pl_month_meta(prev_mk)
    prev_snap = db.get_pl_inventory_snapshot(prev_mk)
    cur_snap = db.get_pl_inventory_snapshot(mk)
    today = datetime.date.today()
    is_current_month = (year == today.year and month == today.month)
    live = live_inventory_valuation(db) if is_current_month else None

    if meta["beg_food_inv"] is not None:
        beg_food = float(meta["beg_food_inv"])
        beg_food_src = "saved"
    elif prev_meta["end_food_inv"] is not None:
        beg_food = float(prev_meta["end_food_inv"])
        beg_food_src = "prior month ending"
    elif prev_snap is not None:
        beg_food = float(prev_snap["food_value"])
        beg_food_src = "prior Inventory Count"
    else:
        beg_food = 0.0
        beg_food_src = "default 0"

    if meta["end_food_inv"] is not None:
        end_food = float(meta["end_food_inv"])
        end_food_src = "saved"
    elif cur_snap is not None:
        end_food = float(cur_snap["food_value"])
        end_food_src = "Inventory Count snapshot"
    elif live is not None:
        end_food = float(live["food_value"])
        end_food_src = "live Inventory Count"
    else:
        end_food = 0.0
        end_food_src = "default 0"

    if meta["beg_bev_inv"] is not None:
        beg_bev = float(meta["beg_bev_inv"])
    elif prev_meta["end_bev_inv"] is not None:
        beg_bev = float(prev_meta["end_bev_inv"])
    elif prev_snap is not None:
        beg_bev = float(prev_snap["bev_value"])
    else:
        beg_bev = 0.0

    if meta["end_bev_inv"] is not None:
        end_bev = float(meta["end_bev_inv"])
    elif cur_snap is not None:
        end_bev = float(cur_snap["bev_value"])
    elif live is not None:
        end_bev = float(live["bev_value"])
    else:
        end_bev = 0.0

    return {
        "beg_food_inv": round(beg_food, 2),
        "end_food_inv": round(end_food, 2),
        "beg_bev_inv": round(beg_bev, 2),
        "end_bev_inv": round(end_bev, 2),
        "staff_meals": round(float(meta["staff_meals"] or 0.0), 2),
        "comp_meals": round(float(meta["comp_meals"] or 0.0), 2),
        "beg_food_src": beg_food_src,
        "end_food_src": end_food_src,
    }


def compute_month_pl(db, year, month):
    """Compute P&L for one calendar month.
    Food cost (HOSP203 p. 252): Beginning Inv + Food Purchases - Ending Inv - Staff/Comp Meals.
    """
    first_d, last_d = month_bounds(year, month)
    mk = month_key(year, month)
    daily = db.sum_pl_daily_sales(first_d.isoformat(), last_d.isoformat())
    inv = resolve_month_inventory(db, year, month)
    # 0.3.24: all food purchases = Food - Direct + Food - Storeroom (+ any 0.3.23 directs)
    buy = purchases_for_range(db, first_d, last_d)

    food_cost = round(
        inv["beg_food_inv"] + buy["food_all"] - inv["end_food_inv"]
        - inv["staff_meals"] - inv["comp_meals"],
        2,
    )
    bev_cost = round(
        inv["beg_bev_inv"] + buy["beverage"] - inv["end_bev_inv"],
        2,
    )
    food_note = (
        f"Month food cost: Beg Inv ({inv['beg_food_inv']:,.2f}) + Purchases "
        f"({buy['food_all']:,.2f}) - End Inv ({inv['end_food_inv']:,.2f}) "
        f"- Staff/Comp ({inv['staff_meals'] + inv['comp_meals']:,.2f})."
    )

    labor = compute_labor(db, first_d, last_d)
    total_sales = round(daily["food_sales"] + daily["bev_sales"], 2)
    other_groups = _expense_groups_for_month(db, "other_controllable", mk, total_sales)
    non_ctrl_groups = _expense_groups_for_month(db, "non_controllable", mk, total_sales)
    targets = db.get_pl_targets()

    return _assemble_report(
        period_type="month",
        period_label=format_month_label(year, month),
        date_range_label=f"{MONTH_NAMES[month - 1]} 1 - {last_d.day}, {year}",
        food_sales=daily["food_sales"],
        bev_sales=daily["bev_sales"],
        food_cost=food_cost,
        bev_cost=bev_cost,
        food_cost_note=food_note,
        labor=labor,
        other_groups=other_groups,
        non_ctrl_groups=non_ctrl_groups,
        targets=targets,
        editable_month_key=mk,
    )


def _merge_expense_groups(reports_list, section_key, total_sales):
    """Sum expense groups and lines across multiple monthly reports (read-only)."""
    group_map = {}
    group_order = []
    for rep in reports_list:
        for g in rep[section_key]["groups"]:
            gkey = g["name"]
            if gkey not in group_map:
                group_map[gkey] = {"id": g["id"], "name": g["name"], "line_map": {}, "line_order": []}
                group_order.append(gkey)
            gm = group_map[gkey]
            for ln in g["lines"]:
                lkey = ln["name"]
                if lkey not in gm["line_map"]:
                    gm["line_map"][lkey] = {"id": ln["id"], "name": ln["name"], "amount": 0.0}
                    gm["line_order"].append(lkey)
                gm["line_map"][lkey]["amount"] += ln["amount"]

    out = []
    for gkey in group_order:
        gm = group_map[gkey]
        lines = []
        g_total = 0.0
        for lkey in gm["line_order"]:
            lm = gm["line_map"][lkey]
            amt = round(lm["amount"], 2)
            g_total += amt
            lines.append({
                "id": lm["id"],
                "name": lm["name"],
                "amount": amt,
                "pct": pct_of(amt, total_sales),
            })
        g_total = round(g_total, 2)
        out.append({
            "id": gm["id"],
            "name": gm["name"],
            "lines": lines,
            "total": g_total,
            "pct": pct_of(g_total, total_sales),
        })
    return out


def compute_quarter_pl(db, fy, q):
    """Read-only sum of the 3 months in quarter q (1..4) of fiscal year fy."""
    fy_start = db.get_pl_fy_start_month()
    ms = quarter_months(fy, q, fy_start)
    monthly = [compute_month_pl(db, y, m) for (y, m) in ms]

    food_sales = sum(r["sales"]["food"] for r in monthly)
    bev_sales = sum(r["sales"]["bev"] for r in monthly)
    total_sales = round(food_sales + bev_sales, 2)
    food_cost = sum(r["cost_of_sales"]["food"] for r in monthly)
    bev_cost = sum(r["cost_of_sales"]["bev"] for r in monthly)

    labor = {
        "management": round(sum(r["labor"]["management"] for r in monthly), 2),
        "staff": round(sum(r["labor"]["staff"] for r in monthly), 2),
        "benefits": round(sum(r["labor"]["benefits"] for r in monthly), 2),
        "benefits_pct": db.get_pl_benefits_pct(),
        "total": round(sum(r["labor"]["total"] for r in monthly), 2),
    }

    other_groups = _merge_expense_groups(monthly, "other_controllable", total_sales)
    non_ctrl_groups = _merge_expense_groups(monthly, "non_controllable", total_sales)
    targets = db.get_pl_targets()

    (y1, m1), (y3, m3) = ms[0], ms[-1]
    _, last_d = month_bounds(y3, m3)
    return _assemble_report(
        period_type="quarter",
        period_label=format_quarter_label(fy, q, fy_start),
        date_range_label=f"{MONTH_SHORT[m1 - 1]} 1, {y1} - {MONTH_SHORT[m3 - 1]} {last_d.day}, {y3}",
        food_sales=food_sales,
        bev_sales=bev_sales,
        food_cost=food_cost,
        bev_cost=bev_cost,
        food_cost_note="Quarter total: read-only sum of the 3 months in this quarter.",
        labor=labor,
        other_groups=other_groups,
        non_ctrl_groups=non_ctrl_groups,
        targets=targets,
        editable_month_key=None,
    )


def compute_year_pl(db, fy):
    """Read-only sum of all 4 quarters (12 months) in fiscal year fy,
    plus a clean Q1-Q4 Quarterly Breakdown."""
    fy_start = db.get_pl_fy_start_month()
    q_reports = [compute_quarter_pl(db, fy, q) for q in range(1, 5)]

    food_sales = sum(r["sales"]["food"] for r in q_reports)
    bev_sales = sum(r["sales"]["bev"] for r in q_reports)
    total_sales = round(food_sales + bev_sales, 2)
    food_cost = sum(r["cost_of_sales"]["food"] for r in q_reports)
    bev_cost = sum(r["cost_of_sales"]["bev"] for r in q_reports)

    labor = {
        "management": round(sum(r["labor"]["management"] for r in q_reports), 2),
        "staff": round(sum(r["labor"]["staff"] for r in q_reports), 2),
        "benefits": round(sum(r["labor"]["benefits"] for r in q_reports), 2),
        "benefits_pct": db.get_pl_benefits_pct(),
        "total": round(sum(r["labor"]["total"] for r in q_reports), 2),
    }

    other_groups = _merge_expense_groups(q_reports, "other_controllable", total_sales)
    non_ctrl_groups = _merge_expense_groups(q_reports, "non_controllable", total_sales)
    targets = db.get_pl_targets()

    quarters_summary = []
    for idx, qr in enumerate(q_reports, 1):
        quarters_summary.append({
            "quarter": f"Q{idx}",
            "label": qr["period_label"],
            "sales": qr["sales"]["total"],
            "food_cost": qr["cost_of_sales"]["food"],
            "food_cost_pct": qr["cost_of_sales"]["food_pct"],
            "food_flag": qr["flags"]["food_cost"],
            "labor": qr["labor"]["total"],
            "labor_pct": qr["labor"]["total_pct"],
            "labor_flag": qr["flags"]["labor"],
            "prime_cost": qr["prime_cost"]["total"],
            "prime_cost_pct": qr["prime_cost"]["pct"],
            "prime_flag": qr["flags"]["prime_cost"],
            "net_profit": qr["net_profit"]["total"],
            "net_profit_pct": qr["net_profit"]["pct"],
        })

    ms = fiscal_year_months(fy, fy_start)
    (y1, m1), (y12, m12) = ms[0], ms[-1]
    _, last_d = month_bounds(y12, m12)
    return _assemble_report(
        period_type="year",
        period_label=format_year_label(fy, fy_start),
        date_range_label=f"{MONTH_SHORT[m1 - 1]} 1, {y1} - {MONTH_SHORT[m12 - 1]} {last_d.day}, {y12}",
        food_sales=food_sales,
        bev_sales=bev_sales,
        food_cost=food_cost,
        bev_cost=bev_cost,
        food_cost_note="Fiscal year total: read-only sum of all 12 months (Q1 - Q4).",
        labor=labor,
        other_groups=other_groups,
        non_ctrl_groups=non_ctrl_groups,
        targets=targets,
        editable_month_key=None,
        quarters=quarters_summary,
    )
