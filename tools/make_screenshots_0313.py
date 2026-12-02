# 0.3.13 screenshots: Edit Item (1 case of 12 kg, #10 can), Inventory, Recipe Manager search,
# Cost Card with a synced Menu Price, and the Menu, all with zebra stripes and the hop bar.
# Usage: DISPLAY=:84 python3 tools/make_screenshots_0313.py OUT_DIR
# Needs a window manager and ImageMagick "import".
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import menu, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, HomeScreen, InventoryScreen, ItemDialog  # noqa: E402
from brigadeos.ui_menu import EnterSalesDialog, MenuItemDialog, MenuScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, RecipeListScreen  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def grab(app, x, y, w, h, path):
    pump(app, 6)
    time.sleep(0.45)
    app.update()
    x, y, w, h = int(max(0, x)), int(max(0, y)), int(max(1, w)), int(max(1, h))
    subprocess.run(["import", "-window", "root", "-crop",
                    f"{w}x{h}+{x}+{y}", "+repage", path],
                   check=True, timeout=20)
    print(" ", os.path.basename(path), f"{w}x{h}+{x}+{y}")


def shot_app(app, name):
    pump(app, 4)
    bottom = app.winfo_rooty() + app.winfo_height() + 6
    grab(app, 0, 0, 1024, min(800, max(768, bottom)), os.path.join(out, name))


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def shot_dialog(app, dlg, name, pad=6):
    """Capture just the dialog window itself (its own X window), nothing behind it."""
    pump(app, 10)
    time.sleep(0.45)
    app.update()
    path = os.path.join(out, name)
    subprocess.run(["import", "-window", hex(dlg.winfo_id()), "+repage", path],
                   check=True, timeout=20)
    print(" ", name)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")

flour = db.add_item(dict(
    area="Dry", description="Flour, bread", unit="kg", on_hand=4, par=2,
    pack_count=1, pack_size="bag", purchase_weight=25, weight_unit="kg",
    price=21.50, vendor="Mill Co", allergens="Wheat"))
beef = db.add_item(dict(
    area="Cold", description="Beef, ground", unit="kg", on_hand=3, par=2,
    pack_count=1, pack_size="pack", purchase_weight=2, weight_unit="kg",
    price=16, vendor="Custom Foods"))
lettuce = db.add_item(dict(
    area="Cold", description="Lettuce, romaine", unit="kg", on_hand=2, par=1,
    pack_count=1, pack_size="each", purchase_weight=1, weight_unit="kg",
    price=3, vendor="Produce Co"))
potato = db.add_item(dict(
    area="Dry", description="Potatoes", unit="kg", on_hand=8, par=5,
    pack_count=1, pack_size="bag", purchase_weight=5, weight_unit="kg",
    price=6, vendor="Produce Co"))
cheese = db.add_item(dict(
    area="Cold", description="Cheddar, shredded", unit="kg", on_hand=1, par=1,
    pack_count=1, pack_size="bag", purchase_weight=2, weight_unit="kg",
    price=14, vendor="Dairy Co", allergens="Milk"))
pasta = db.add_item(dict(
    area="Dry", description="Pasta, dry", unit="kg", on_hand=4, par=2,
    pack_count=1, pack_size="box", purchase_weight=5, weight_unit="kg",
    price=8, vendor="Sysco", allergens="Wheat"))
# $5.00 for 16 each => $0.3125/each, shown in full on the Cost Card
cups = db.add_item(dict(
    area="Dry", description="Portion cup", unit="each", on_hand=40, par=24,
    pack_count=16, pack_size="each", purchase_weight=16, weight_unit="each",
    price=5, vendor="Packaging Co"))
beer = db.add_item(dict(
    area="Bar", description="Bottled Beer", unit="bottle", on_hand=24, par=12,
    pack_count=24, pack_size="bottle", purchase_weight=24, weight_unit="each",
    price=24, vendor="Local Brewery", allergens="Gluten"))
roll = db.add_item(dict(
    area="Dry", description="Dinner roll", unit="each", on_hand=30, par=12,
    pack_count=12, pack_size="pack", purchase_weight=12, weight_unit="each",
    price=4.80, vendor="Bakery", allergens="Wheat, Milk"))

# A La Carte dishes
steak = db.add_recipe("Steak Frites", portions=1, menu_price=24, station="Grill",
                      yield_amount=350, yield_unit="g", serving_size=350, serving_unit="g")
db.add_costed_line(steak, beef, 220, "g")
db.add_costed_line(steak, potato, 180, "g")

salad = db.add_recipe("House Salad", portions=1, menu_price=9, station="Garde Manger",
                      yield_amount=150, yield_unit="g", serving_size=150, serving_unit="g")
db.add_costed_line(salad, lettuce, 120, "g")
db.add_costed_line(salad, cheese, 20, "g")

soup = db.add_recipe("Soup of the Day", portions=1, menu_price=8, station="Soup")
db.add_costed_line(soup, flour, 20, "g")
db.add_costed_line(soup, potato, 80, "g")

side_salad = db.add_recipe("Side Salad", portions=1, menu_price=6, station="Garde Manger",
                           yield_amount=80, yield_unit="g", serving_size=80, serving_unit="g")
db.add_costed_line(side_salad, lettuce, 70, "g")

lasagna = db.add_recipe("Pan of Lasagna", portions=12, menu_price=48, station="Hot",
                        is_batch=1, yield_amount=3600, yield_unit="g")
db.add_costed_line(lasagna, pasta, 800, "g")
db.add_costed_line(lasagna, beef, 900, "g")
db.add_costed_line(lasagna, cheese, 400, "g")

mac = db.add_recipe("Tray of Mac and Cheese", portions=10, menu_price=36, station="Hot",
                    is_batch=1, yield_amount=2500, yield_unit="g")
db.add_costed_line(mac, pasta, 600, "g")
db.add_costed_line(mac, cheese, 500, "g")

sampler = db.add_recipe("Tasting Trio", portions=1, menu_price=12, station="Pass",
                        yield_amount=120, yield_unit="g", serving_size=120, serving_unit="g")
db.add_costed_line(sampler, beef, 40, "g")
db.add_costed_line(sampler, cups, 1, "each")
db.add_costed_line(sampler, potato, 60, "g")
db.add_recipe("Okonomiyaki Sauce", portions=1, menu_price=None, station="Pass")

m_steak = db.add_menu_item("Steak Frites", section="Mains", recipe_id=steak, menu_price=24)
db.add_menu_side(m_steak, item_id=roll, amount=1, unit="each")
m_salad = db.add_menu_item("House Salad", section="Mains", recipe_id=salad, menu_price=9)
m_soup = db.add_menu_item("Soup of the Day", section="Mains", recipe_id=soup, menu_price=8)
m_trio = db.add_menu_item("Tasting Trio", section="Appetizers", recipe_id=sampler, menu_price=12)
db.add_menu_item("Side Salad", section="Sides", recipe_id=side_salad, menu_price=6)
db.add_menu_item("Bottled Beer", section="Beverages", item_id=beer, menu_price=5)
db.add_menu_item("Pan of Lasagna", section=menu.SECTION_BATCH, recipe_id=lasagna, menu_price=48)
db.add_menu_item("Tray of Mac and Cheese", section=menu.SECTION_BATCH, recipe_id=mac, menu_price=36)

pid = db.add_sales_period("Dec 2026")
db.set_active_sales_period(pid)
db.set_units_sold(pid, m_steak, 42)
db.set_units_sold(pid, m_salad, 18)
db.set_units_sold(pid, m_soup, 7)
db.set_units_sold(pid, m_trio, 11)

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 01 Edit Item: 1 case of 12 kg for $72.00, no checkbox
rice = db.add_item(dict(area="Dry", description="Rice, jasmine", unit="kg", on_hand=12, par=8,
                        vendor="Mill Co"))
ItemDialog(app, "Dry", db.get_item(rice), lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+60+60"); pump(app, 6)
dlg.v["pack_count"].set("1"); dlg.v["pack_size"].set("case")
dlg.v["each_size"].set("12"); dlg.v["each_unit"].set("kg"); dlg.v["price"].set("72.00")
pump(app, 12)
shot_dialog(app, dlg, "01-edit-item-case-of-12-kg.png")
# 01b: the Bought As unit list with #10 can in it
def find(w, cls):
    for c in w.winfo_children():
        if c.winfo_class() == cls and c.cget("textvariable") == str(dlg.v["pack_size"]):
            return c
        r = find(c, cls)
        if r:
            return r
cb = find(dlg, "TCombobox")
dlg.v["pack_count"].set("1"); dlg.v["pack_size"].set("case")
dlg.v["each_size"].set("6"); dlg.v["each_unit"].set("#10 can"); dlg.v["price"].set("31.50")
pump(app, 12)
shot_dialog(app, dlg, "01b-edit-item-case-of-6-number-10-can.png")
print("   values:", list(cb.cget("values")))
dlg.destroy(); pump(app, 5)

# help picture for How to Use (Oyster Sauce, 12 bottle of 250 mL for $36.00)
if os.environ.get("HELP_IMG"):
    oy = db.add_item(dict(area="Dry", description="Oyster Sauce", unit="bottle", on_hand=4,
                          par=6, vendor="Lee Kum Kee", allergens="Wheat, Soy", pack_count=12,
                          pack_size="bottle", purchase_weight=3000, weight_unit="mL", price=36))
    ItemDialog(app, "Dry", db.get_item(oy), lambda: None)
    pump(app, 16)
    dlg = top_dialog(app)
    dlg.geometry("+60+60"); pump(app, 8)
    shot_dialog(app, dlg, "help_edit_item_full.png")
    subprocess.run(["convert", os.path.join(out, "help_edit_item_full.png"), "-resize", "600x",
                    os.environ["HELP_IMG"]], check=True)
    dlg.destroy(); pump(app, 5)

# 02 Inventory with zebra stripes and the hop bar
app.show(InventoryScreen); pump(app, 20)
shot_app(app, "02-inventory-zebra-hop-bar.png")

# 03 Recipe Manager: type "ste" and the blue highlight jumps; the list stays whole
app.show(RecipeListScreen, "recipe"); pump(app, 20)
scr = app.current
scr.search_entry.focus_force(); pump(app, 4)
scr.search_var.set("sal"); pump(app, 10)
shot_app(app, "03-recipe-manager-search-zebra-hop-bar.png")

# 04 Cost Card: Menu Price changed in Edit Menu Item (14.50) shows here
app.show(MenuScreen); pump(app, 12)
MenuItemDialog(app, db.get_menu_item(m_trio), "Appetizers", lambda: None)
pump(app, 12)
dlg = top_dialog(app)
dlg.price_var.set("14.50"); pump(app, 4)
dlg.save(); pump(app, 8)
print("   recipe price now:", db.get_recipe(sampler)["menu_price"])
app.show(DishScreen, sampler, "cost"); pump(app, 20)
app.current.lines.selection_remove(*app.current.lines.selection())
pump(app, 8)
shot_app(app, "04-cost-card-zebra-hop-bar-synced-price.png")

# 05 Menu with the hop bar and BCG rows
app.show(MenuScreen); pump(app, 20)
scr = app.current
scr.nb.select(0); pump(app, 8)
scr.trees["Mains"].selection_remove(*scr.trees["Mains"].selection())
pump(app, 6)
shot_app(app, "05-menu-hop-bar-bcg.png")

# 06 Edit Menu Item with a side: the helper note (extra)
MenuItemDialog(app, db.get_menu_item(m_steak), "Mains", lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+40+16"); pump(app, 12)
shot_dialog(app, dlg, "06-edit-menu-item-sides-note.png")
dlg.destroy(); pump(app, 5)

app.destroy()
print("done", out)
