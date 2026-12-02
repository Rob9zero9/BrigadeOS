# 0.3.12 screenshots: Home with Menu, Menu (BCG + Batch tab), Edit Menu Item,
# Enter Sales, and Cost Card dual checkboxes with an unclipped $0.3125/each.
# Usage: DISPLAY=:84 python3 tools/make_screenshots_0312.py OUT_DIR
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
from brigadeos.ui import App, HomeScreen  # noqa: E402
from brigadeos.ui_menu import EnterSalesDialog, MenuItemDialog, MenuScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen  # noqa: E402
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


def shot_dialog(app, dlg, name, pad=8):
    pump(app, 8)
    y = max(0, dlg.winfo_rooty() - 28)
    x = max(0, dlg.winfo_rootx() - pad)
    w = dlg.winfo_width() + pad * 2
    h = dlg.winfo_height() + (dlg.winfo_rooty() - y) + pad
    grab(app, x, y, w, h, os.path.join(out, name))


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

# Batch / Catering
lasagna = db.add_recipe("Pan of Lasagna", portions=12, menu_price=48, station="Hot",
                        is_batch=1, yield_amount=3600, yield_unit="g")
db.add_costed_line(lasagna, pasta, 800, "g")
db.add_costed_line(lasagna, beef, 900, "g")
db.add_costed_line(lasagna, cheese, 400, "g")

mac = db.add_recipe("Tray of Mac and Cheese", portions=10, menu_price=36, station="Hot",
                    is_batch=1, yield_amount=2500, yield_unit="g")
db.add_costed_line(mac, pasta, 600, "g")
db.add_costed_line(mac, cheese, 500, "g")

# Cost Card demo dish with $0.3125/each
sampler = db.add_recipe("Tasting Trio", portions=1, menu_price=12, station="Pass",
                        yield_amount=120, yield_unit="g", serving_size=120, serving_unit="g")
db.add_costed_line(sampler, beef, 40, "g")
db.add_costed_line(sampler, cups, 1, "each")

# Menu
m_steak = db.add_menu_item("Steak Frites", section="Mains", recipe_id=steak, menu_price=24)
db.add_menu_side(m_steak, item_id=roll, amount=1, unit="each")
m_salad = db.add_menu_item("House Salad", section="Mains", recipe_id=salad, menu_price=9)
m_soup = db.add_menu_item("Soup of the Day", section="Mains", recipe_id=soup, menu_price=8)
db.add_menu_item("House Salad", section="Sides", recipe_id=salad, menu_price=6)
db.add_menu_item("Bottled Beer", section="Beverages", item_id=beer, menu_price=5)
db.add_menu_item("Pan of Lasagna", section=menu.SECTION_BATCH, recipe_id=lasagna, menu_price=48)
db.add_menu_item("Tray of Mac and Cheese", section=menu.SECTION_BATCH, recipe_id=mac, menu_price=36)

pid = db.add_sales_period("Dec 2026")
db.set_active_sales_period(pid)
db.set_units_sold(pid, m_steak, 42)
db.set_units_sold(pid, m_salad, 18)
db.set_units_sold(pid, m_soup, 7)

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 01 Home with Menu under Cost Cards
app.show(HomeScreen); pump(app, 16)
shot_app(app, "01-home-with-menu.png")

# 02 Menu Mains with BCG classes
app.show(MenuScreen); pump(app, 20)
scr = app.current
scr.nb.select(0)
pump(app, 8)
if "Mains" in scr.trees:
    scr.trees["Mains"].selection_remove(*scr.trees["Mains"].selection())
pump(app, 6)
shot_app(app, "02-menu-mains-bcg.png")

# 03 Batch / Catering tab
idx = menu.SECTIONS.index(menu.SECTION_BATCH)
scr.nb.select(idx)
pump(app, 10)
scr.trees[menu.SECTION_BATCH].selection_remove(*scr.trees[menu.SECTION_BATCH].selection())
pump(app, 6)
shot_app(app, "03-menu-batch-catering.png")

# 04 Edit Menu Item (Steak Frites with a side and live preview)
app.show(MenuScreen); pump(app, 12)
scr = app.current
scr.nb.select(0)
pump(app, 6)
scr.trees["Mains"].selection_set(str(m_steak))
MenuItemDialog(app, db.get_menu_item(m_steak), "Mains", lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+40+16"); pump(app, 12)
shot_dialog(app, dlg, "04-edit-menu-item.png")
dlg.destroy(); pump(app, 5)

# 05 Enter Sales
EnterSalesDialog(app, lambda: None)
pump(app, 16)
dlg = top_dialog(app)
# keep the dialog fully on the 1024-wide screen
dlg.geometry("+80+40"); pump(app, 12)
shot_dialog(app, dlg, "05-enter-sales.png")
dlg.destroy(); pump(app, 5)

# 06 Cost Card: both checkboxes and an unclipped $0.3125/each
app.show(DishScreen, sampler, "cost"); pump(app, 20)
app.current.lines.selection_remove(*app.current.lines.selection())
pump(app, 8)
shot_app(app, "06-cost-card-batch-checkbox-unit-cost.png")

app.destroy()
print("done", out)
