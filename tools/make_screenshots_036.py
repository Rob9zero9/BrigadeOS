# 0.3.6 screenshots: Cost Card (Yield % column), Yields page, Baker's Percentage, and extras.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_036.py OUT_DIR
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, InventoryScreen, ItemDialog  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def grab(app, x, y, w, h, path):
    for _ in range(5):
        app.update()
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop",
                    f"{int(w)}x{int(h)}+{int(x)}+{int(y)}", "+repage", path],
                   check=True, timeout=20)


def shot(app, widget, name, extra_w=0, extra_h=0):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(),
         widget.winfo_width() + extra_w, widget.winfo_height() + extra_h,
         os.path.join(out, name))


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
onion = db.add_item(dict(area="Cold", description="Onions, yellow", unit="kg", price=3,
                         purchase_weight=1, weight_unit="kg", yield_pct=89))
carrot = db.add_item(dict(area="Cold", description="Carrots", unit="kg", price=2.4,
                          purchase_weight=1, weight_unit="kg", yield_pct=81))
chuck = db.add_item(dict(area="Cold", description="Beef chuck roll", unit="kg", price=11,
                         purchase_weight=1, weight_unit="kg", yield_pct=80))
salt = db.add_item(dict(area="Dry", description="Kosher salt", unit="kg", price=1.2,
                        purchase_weight=1, weight_unit="kg"))
wine = db.add_item(dict(area="Bar", description="Red wine, house", unit="btl", price=9,
                        purchase_weight=750, weight_unit="ml", pour_size=6, pour_unit="fl oz"))
db.add_item(dict(area="Bar", description="Vodka, well", unit="btl", price=30,
                 purchase_weight=750, weight_unit="ml", pour_size=1.5, pour_unit="fl oz",
                 pack_size="750 ml bottle"))
db.add_item(dict(area="Bar", description="Lager, draft", unit="half keg", price=120,
                 purchase_weight=15.5, weight_unit="gal", pour_size=16, pour_unit="fl oz",
                 pack_size="Half keg (15.5 gal)", par=2, on_hand=1))
db.add_item(dict(area="Chemical", description="Quat sanitizer", unit="each", price=20,
                 purchase_weight=1, weight_unit="gal", pack_size="1 gal jug",
                 sds="https://example.com/quat-sds.pdf"))
stock = db.add_item(dict(area="House-Made", description="Beef stock", unit="L",
                         cost_per=1.8, cost_basis="L"))
r = db.add_recipe("Beef stew", portions=8, menu_price=16)
main = db.add_costed_line(r, chuck, 2, "kg")
db.add_costed_line(r, onion, 500, "g")
db.add_costed_line(r, carrot, 400, "g")
db.add_costed_line(r, wine, 250, "ml")
db.add_costed_line(r, stock, 1.5, "L")
db.add_costed_line(r, salt, 20, "g")
db.add_text_line(r, "Black pepper to taste")
db.update_recipe(r, main_line_id=main)

app = App(db)
app.geometry("1200x760+0+0")
app.after(300, app.quit)
app.mainloop()

# 1. Cost Card with the Yield % column and Title Case headers
from brigadeos.ui_recipes import DishScreen  # noqa: E402
app.show(DishScreen, r, "cost"); app.update(); time.sleep(0.3)
shot(app, app, "01-cost-card-yield-column.png")

# 2. Yields page (Fruits & Vegetables, then Pastas & Grains)
from brigadeos.ui_yields import YieldDialog, YieldsScreen  # noqa: E402
app.show(YieldsScreen); app.update(); time.sleep(0.3)
scr = app.current
scr.nb.select(1); app.update()
shot(app, app, "02-yields-fruits-vegetables.png")
scr.nb.select(2); app.update()
shot(app, app, "03-yields-pastas-grains.png")
scr.nb.select(0); app.update()
shot(app, app, "04-yields-meats-seafood.png")

# Source column: a custom typed source on the page, and the type-in drop-down
db.add_yield(dict(category="Pastas & Grains", item="Farro, house test",
                  cooked_pct="210", source="My trim test"))
scr.nb.select(2); scr.refresh(); app.update(); time.sleep(0.2)
shot(app, app, "14-yields-source-column.png")
# scroll the new row into view if needed
tree = scr.trees["Pastas & Grains"]
for iid in tree.get_children():
    if tree.item(iid, "values")[0] == "Farro, house test":
        tree.selection_set(iid); tree.see(iid); break
app.update(); time.sleep(0.15)
shot(app, app, "14-yields-source-column.png")
YieldDialog(scr, None, "Pastas & Grains")
app.update(); time.sleep(0.35)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.v["item"].set("Farro, house test")
dlg.v["cooked_pct"].set("210")
dlg.v["source"].set("My trim test")
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "15-yields-source-dialog.png", extra_h=8)
dlg.destroy(); app.update()

# 3. Baker's Percentage with the worked example, then a 5 kg batch
from brigadeos.ui_bakers import BakersScreen  # noqa: E402
app.show(BakersScreen); app.update()
app.current.load_example(); app.update()
shot(app, app, "05-bakers-percentage-example.png")
app.current.dough_w.set("5000"); app.current.work_weights(); app.update()
shot(app, app, "06-bakers-percentage-5kg-batch.png")

# 4. Extras: Bar tab with cost per pour, a Bar item form, Chemical tab with SDS, Settings credit
app.show(InventoryScreen); app.update()
inv = app.current
inv.nb.select(4); app.update()
shot(app, app, "07-inventory-bar-cost-per-pour.png")
ItemDialog(app, "Bar", db.get_item(wine), lambda: None)
app.update(); time.sleep(0.35)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "08-bar-item-pour-size.png", extra_h=8)
dlg.destroy(); app.update()
inv.nb.select(5); app.update()
shot(app, app, "09-inventory-chemical-sds.png")
chem = [i for i in db.list_items("Chemical")][0]
ItemDialog(app, "Chemical", chem, lambda: None)
app.update(); time.sleep(0.35)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "10-chemical-item-sds.png", extra_h=8)
dlg.destroy(); app.update()
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
app.show(SettingsScreen); app.update()
shot(app, app, "11-settings-credit-line.png")
app.destroy()
print("wrote", out)
for name in sorted(os.listdir(out)):
    print(" ", name, os.path.getsize(os.path.join(out, name)))
