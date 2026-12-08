# 0.3.17 review screenshots: the Catering page (Event, Cost Card, charges, Checklist), the
# saved events list, the customer quote PDF and the checklist PDF, with the Local Rotary event.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_0317.py OUT_DIR
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import catering, pdf, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App  # noqa: E402
from brigadeos.ui_catering import (CateringScreen, ChargeDialog, EventListDialog,  # noqa: E402
                                   LineDialog)
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def shot(app, name, geom="1024x800+0+0"):     # 768 high window + the title bar
    pump(app, 8)
    time.sleep(0.4)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", geom, "+repage",
                    os.path.join(out, name)], check=True, timeout=20)
    print(" ", name)


def png_from_pdf(path, name):
    base = os.path.join(out, name)
    subprocess.run(["pdftoppm", "-r", "110", "-png", path, base], check=True)
    pages = sorted(f for f in os.listdir(out) if f.startswith(name + "-"))
    for i, f in enumerate(pages, 1):
        os.replace(os.path.join(out, f), os.path.join(out, f"{name}{'' if i == 1 else '-p%d' % i}.png"))
    print(" ", name + ".png")


db = Database()
db.set_currency("$")
db.set_restaurant_name("Derrek's Kitchen Catering")
db.set_business_contact("010-0000-0000")


def recipe(name, food_total, portions):
    it = db.add_item(dict(area="Dry", description=f"{name} (batch ingredients)", unit="ea",
                          price=food_total))
    r = db.add_recipe(name, portions=portions, q_factor_pct=8, is_batch=1)
    db.add_costed_line(r, it, 1, "ea")
    return r


for n, f, p in (("Lasagna", 123.78, 50), ("Green Beans", 11.90, 58), ("Corn", 13.05, 50),
                ("Dinner Roll", 3.59, 50), ("Lemonade", 10.50, 70)):
    recipe(n, f, p)
db.add_item(dict(area="Bar", description="Pepsi, can", unit="cs", pack_count=12, price=5.16))

app = App(db)
app.geometry("1024x768+0+0")
pump(app, 30)
app.show(CateringScreen)
scr = app.current
pump(app)
scr.set_event_fields(customer="Rotary Club (Mr. Kim)", event_name="Local Rotary",
                     date="2026-12-20 18:00", address="Community Hall, 12 Main St",
                     final_count_due="2026-12-17", service_style="Buffet",
                     client_budget="About $25 a head, all in", deposit="100",
                     bar_times="No bar (soft drinks only)",
                     dietary="2 vegetarian (no meat lasagna), 1 nut allergy",
                     over_under_pct="5",
                     client_provides="Client brings centerpieces and table numbers. "
                                     "Hall has 8 round tables and a warming kitchen.")
scr.set_top(headcount=63, q_pct=8, fc_pct=32, buffer_pct=1, step="0.50")
for name in ("Lasagna", "Green Beans", "Corn", "Dinner Roll", "Lemonade"):
    d = LineDialog(scr, None)
    d.src.set(name)
    if name == "Lemonade":
        d.qty.set("1.5")
    d.save()
d = LineDialog(scr, None)
d.kind.set("manual"); d.kind_changed()
d.name.set("Sheet Cake (bakery)"); d.cost.set("34"); d.mode.set("fixed"); d.qty.set("2"); d.save()
d = LineDialog(scr, None)
d.kind.set("item"); d.kind_changed(); d.src.set("Pepsi, can"); d.src_changed()
d.unit.set("ea"); d.billing.set("separate"); d.save()
labor = catering.new_charge("Labor (2 cooks, 3 servers, 7 h)", amount=546)
scr.put_charge(labor, 0)
scr.put_charge(catering.new_charge("Delivery / fuel", amount=20), 1)
scr.put_charge(catering.new_charge("Decorations (self)", amount=0))
scr.flush()
pump(app)

scr.nb.select(scr.event_tab)
shot(app, "01-event-tab.png")
scr.nb.select(scr.card_tab)
scr.lines.selection_remove(scr.lines.selection())
scr.charges.selection_remove(scr.charges.selection())
shot(app, "02-cost-card.png")
scr.charges.selection_set("0")
shot(app, "03-charges-section.png")
d = ChargeDialog(scr, None)
d.name.set("DJ"); d.amount.set("300"); d.markup.set("10")
pump(app)
d.geometry("+180+200")
shot(app, "03b-add-charge-dj-markup.png")
d.destroy()
scr.lines.selection_set("6")
d = LineDialog(scr, 6)
d.geometry("+150+120")
shot(app, "02b-line-dialog-pepsi.png")
d.destroy()

qpath = os.path.join(out, "04-customer-quote.pdf")
scr.quote_pdf(qpath)
png_from_pdf(qpath, "04-customer-quote")

scr.nb.select(scr.check_tab)
scr.new_checklist("Drop-off")
rows = [("section", "Food", None), ("item", "Lasagna hotel pans", 3),
        ("item", "Green beans / corn pans", 2), ("item", "Rolls (bags)", 2),
        ("item", "Butter", 1), ("item", "Lemonade concentrate (cans)", 5),
        ("item", "Sheet cakes", 2), ("section", "Dining Ware", None),
        ("item", "Chafing dishes", 4), ("item", "Sterno", 8), ("item", "Lighter", 2),
        ("item", "Serving spoons", 6), ("item", "Tongs", 3), ("item", "Cake knife", 1),
        ("section", "Paper Supplies", None), ("item", "Plates", 70), ("item", "Napkins", 150),
        ("item", "Cups", 100), ("item", "Cutlery kits", 70), ("section", "Event Information",
                                                             None),
        ("item", "Copy of the quote", 1), ("item", "Directions / contact", 1),
        ("item", "Pen", 2)]
for kind, name, qty in rows:
    scr.put_row({"kind": kind, "name": name, "qty": qty})
scr.new_checklist("Full Service")
scr.new_checklist("Bar")
scr.check_cb.current(0); scr.pick_checklist()
scr.check_tree.selection_set("8")
shot(app, "05-checklist-edit.png")
cpath = os.path.join(out, "06-checklist-print.pdf")
scr.print_checklist(cpath)
png_from_pdf(cpath, "06-checklist-print")

tid = scr.save_template("Rotary dinner (template)")
db.save_event(dict(catering.new_event("$"), event_name="Kim wedding rehearsal",
                   customer="Kim family", date="2027-01-09", headcount=40))
scr.nb.select(scr.event_tab)
dlg = EventListDialog(scr)
dlg.geometry("+100+150")
shot(app, "07-saved-events-list.png")
dlg.destroy()
from brigadeos.ui import HomeScreen  # noqa: E402
app.show(HomeScreen)
shot(app, "08-home-with-catering.png")
app.destroy()
