# 0.3.14 screenshots: Inventory (Dry and Bar) with the Tools menu and the new columns,
# Edit Item with the three-tier Bought As and a drained weight, Recipe Manager italics,
# a Cost Card (Serving Size locked on a plated dish), and Add Menu Item (main first).
# Usage: DISPLAY=:84 python3 tools/make_screenshots_0314.py OUT_DIR
# Needs a window manager and ImageMagick "import". Uses a throw-away database.
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import purchase, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, InventoryScreen, ItemDialog  # noqa: E402
from brigadeos.ui_menu import MenuItemDialog, MenuScreen  # noqa: E402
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
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", path],
                   check=True, timeout=20)
    print(" ", os.path.basename(path), f"{w}x{h}+{x}+{y}")


def shot_app(app, name, h=768):
    pump(app, 4)
    grab(app, 0, 0, 1024, h, os.path.join(out, name))


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def shot_dialog(app, dlg, name):
    pump(app, 10)
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", hex(dlg.winfo_id()), "+repage",
                    os.path.join(out, name)], check=True, timeout=20)
    print(" ", name, f"{dlg.winfo_width()}x{dlg.winfo_height()}")


def item(db, area, desc, unit, count, pack, cc, cu, size, su, price, **kw):
    d = dict(area=area, description=desc, unit=unit)
    d.update(purchase.store_bought_as(count, pack, size, su, price, case_count=cc,
                                      case_unit=cu))
    d.update(kw)
    return db.add_item(d)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")

# Dry: the seven Bought As examples (and a drained can)
tom = item(db, "Dry", "Tomatoes, whole peeled", "cn", 1, "cs", "6", "#10 cn", "2890", "g", 29.50,
           on_hand=4, par=12, vendor="Sysco", drained_weight=1750, drained_weight_unit="g")
beans = item(db, "Dry", "Beans, black (#10)", "#10 cn", 1, "cs", "6", "#10 cn", "2840", "g", 42,
             on_hand=8, par=6, vendor="Sysco", drained_weight=1750, drained_weight_unit="g")
tort = item(db, "Dry", "Tortillas, flour 10\"", "pk", 1, "cs", "12", "pk", "10", "ea", 30,
            on_hand=10, par=6, vendor="US Foods", allergens="Wheat")
sugar = item(db, "Dry", "Brown sugar", "bg", 1, "cs", "12", "bg", "2", "lb", 36,
             on_hand=5, par=4, vendor="US Foods")
flour = item(db, "Dry", "Flour, bread", "bg", 1, "bg", "1", "", "3", "kg", 6,
             on_hand=1, par=3, vendor="Mill Co", allergens="Wheat", yield_pct=98)
rice = item(db, "Dry", "Rice, jasmine", "kg", 1, "bg", "1", "", "25", "kg", 40,
            on_hand=30, par=20, vendor="Mill Co")
# Cold
cheese = item(db, "Cold", "Cheddar, sliced", "slc", 4, "blk", "160", "slc", "", "", 64,
              on_hand=300, par=200, vendor="Dairy Co", allergens="Milk")
eggs = item(db, "Cold", "Eggs, large", "ea", 1, "cs", "15", "dz", "", "", 45,
            on_hand=60, par=90, vendor="Dairy Co", allergens="Eggs")
beef = item(db, "Cold", "Beef, ground", "kg", 1, "pk", "1", "", "2", "kg", 16,
            on_hand=3, par=2, vendor="Custom Foods", yield_pct=85)
lettuce = item(db, "Cold", "Lettuce, romaine", "ea", 1, "cs", "24", "ea", "", "", 36,
               on_hand=12, par=12, vendor="Produce Co", yield_pct=75)
# Bar
beer = item(db, "Bar", "Lager, bottled", "btl", 1, "cs", "24", "btl", "355", "mL", 35,
            on_hand=30, par=48, vendor="Local Brewery", allergens="Gluten",
            pour_size=355, pour_unit="mL")
wine = item(db, "Bar", "House Red Wine", "btl", 1, "cs", "12", "btl", "750", "mL", 96,
            on_hand=9, par=6, vendor="Wine Co", pour_size=150, pour_unit="mL")
vodka = item(db, "Bar", "Vodka", "btl", 1, "cs", "6", "btl", "1", "L", 120,
             on_hand=4, par=3, vendor="Spirits Co", pour_size=44, pour_unit="mL")
amaro = item(db, "Bar", "Amaro", "btl", 1, "btl", "1", "", "70", "cL", 32,
             on_hand=2, par=1, vendor="Spirits Co", pour_size=3, pour_unit="cL")
syrup = item(db, "Bar", "Simple syrup", "jug", 1, "cs", "4", "jug", "1", "gal", 48,
             on_hand=1, par=2, vendor="Bar Supply", pour_size=0.5, pour_unit="fl oz")

# Recipes: plated dishes, a prep, and a House-Made sauce
salsa = db.add_recipe("Salsa Roja", portions=20, is_prep=1, station="Prep",
                      yield_amount=2000, yield_unit="g")
db.add_costed_line(salsa, tom, 1, "#10 cn")
aioli = db.add_recipe("Garlic Aioli", portions=30, station="Prep",
                      yield_amount=1000, yield_unit="g")
db.add_costed_line(aioli, eggs, 4, "ea")
db.add_item(dict(area="House-Made", description="Garlic Aioli", unit="kg", recipe_id=aioli,
                 on_hand=1))
tacos = db.add_recipe("Beef Tacos", portions=1, menu_price=14, station="Line")
db.add_costed_line(tacos, beef, 120, "g")
db.add_costed_line(tacos, tort, 3, "ea")
db.add_costed_line(tacos, cheese, 2, "slc")
db.add_costed_line(tacos, lettuce, 0.25, "ea")
burger = db.add_recipe("Cheeseburger", portions=1, menu_price=16, station="Grill")
db.add_costed_line(burger, beef, 180, "g")
db.add_costed_line(burger, cheese, 2, "slc")
omelette = db.add_recipe("Three-Egg Omelette", portions=1, menu_price=11, station="Line")
db.add_costed_line(omelette, eggs, 3, "ea")
db.add_costed_line(omelette, cheese, 1, "slc")
db.add_recipe("Black Bean Soup", portions=12, station="Soup", serving_size=300,
              serving_unit="g", yield_amount=3600, yield_unit="g")
db.add_menu_item("Cheeseburger", section="Mains", recipe_id=burger, menu_price=16)

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 01 Inventory, Dry tab: no Status column, Unit Cost, Yield % last, red low rows
app.show(InventoryScreen); pump(app, 20)
inv = app.current
inv.nb.select(list(inv.trees).index("Dry")); pump(app, 10)
for t in inv.trees.values():
    t.selection_remove(*t.selection())
shot_app(app, "01_inventory_dry.png")
# 01c the same tab in a 1280 px window: every column in view (extra)
app.geometry("1280x800+0+0"); pump(app, 20)
grab(app, 0, 0, 1280, 800, os.path.join(out, "01c_inventory_dry_1280.png"))
app.geometry("1024x768+0+0"); pump(app, 20)
# 01b the Tools menu open (extra)
b = inv.tools_btn
inv.tools_menu.post(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
pump(app, 10)
shot_app(app, "01b_inventory_tools_menu.png")
inv.tools_menu.unpost(); pump(app, 6)

# 02 Inventory, Bar tab: wider Cost per Pour
inv.nb.select(list(inv.trees).index("Bar")); pump(app, 10)
for t in inv.trees.values():
    t.selection_remove(*t.selection())
# the Bar tab is wider than 1024 px (Cost per Pour): show its right-hand side
inv.trees["Bar"].xview_moveto(1.0); pump(app, 8)
shot_app(app, "02_inventory_bar.png")
inv.trees["Bar"].xview_moveto(0.0)
app.geometry("1280x800+0+0"); pump(app, 20)
grab(app, 0, 0, 1280, 800, os.path.join(out, "02c_inventory_bar_1280.png"))
app.geometry("1024x768+0+0"); pump(app, 20)

# 03 Edit Item: 1 cs x 6 #10 cn x 2,840 g, $42.00, drained 1,750 g per can -> $4.00/kg
ItemDialog(app, "Dry", db.get_item(beans), lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+40+10"); pump(app, 10)
print("   preview:", dlg.preview.cget("text"))
shot_dialog(app, dlg, "03_edit_item_3tier_drained.png")
dlg.destroy(); pump(app, 5)

# 04 Recipe Manager: italics for Prep / House-Made, with the legend
app.show(RecipeListScreen, "recipe"); pump(app, 20)
scr = app.current
scr.tree.selection_remove(*scr.tree.selection()); pump(app, 6)
shot_app(app, "04_recipe_manager_italics.png")

# 05 Cost Card: a single-portion plated dish (Serving Size greyed out)
app.show(DishScreen, tacos, "cost"); pump(app, 20)
app.current.lines.selection_remove(*app.current.lines.selection()); pump(app, 6)
shot_app(app, "05_cost_card.png")

# 06 Add Menu Item: Main Recipe / Item first, Menu Name filled in from it
app.show(MenuScreen); pump(app, 12)
MenuItemDialog(app, None, "Mains", lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+40+16"); pump(app, 8)
lab = [c for c in dlg.main_cb.cget("values") if "Beef Tacos" in c][0]
dlg.main_var.set(lab); dlg._on_main(); pump(app, 10)
print("   menu name:", dlg.name_var.get())
shot_dialog(app, dlg, "06_add_menu_item.png")
dlg.destroy(); pump(app, 5)

app.destroy()
print("done", out)
