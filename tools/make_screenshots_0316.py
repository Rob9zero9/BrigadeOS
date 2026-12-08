# 0.3.16 screenshots: Recipe Manager tabs, # and Category columns, the Recipe page header, the
# Prep box moving a recipe to the Prep tab, Home with Recipe Book, the Recipe Book list and page,
# a scaled Recipe Book PDF, Inventory and Menu with the # column.
# Usage: DISPLAY=:77 python3 tools/make_screenshots_0316.py OUT_DIR   (needs a window manager)
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import pdf, purchase, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, HomeScreen, InventoryScreen  # noqa: E402
from brigadeos.ui_menu import MenuScreen  # noqa: E402
from brigadeos.ui_recipes import (BookScreen, DishScreen, RecipeBookScreen,  # noqa: E402
                                  RecipeListScreen)
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def shot(app, name, h=800):     # 768 high window + the title bar
    pump(app, 8)
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", f"1024x{h}+0+0", "+repage",
                    os.path.join(out, name)], check=True, timeout=20)
    print(" ", name)


def item(db, area, desc, unit, count, pack, cc, cu, size, su, price, **kw):
    d = dict(area=area, description=desc, unit=unit)
    d.update(purchase.store_bought_as(count, pack, size, su, price, case_count=cc, case_unit=cu))
    d.update(kw)
    return db.add_item(d)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
beef = item(db, "Cold", "Beef, ground", "kg", 1, "pk", "1", "", "2", "kg", 16, on_hand=3, par=2)
chk = item(db, "Cold", "Chicken thighs", "kg", 1, "cs", "1", "", "10", "kg", 45, on_hand=8)
bean = item(db, "Dry", "Green beans", "kg", 1, "cs", "1", "", "5", "kg", 12, on_hand=2)
flour = item(db, "Dry", "Flour, bread", "kg", 1, "bg", "1", "", "25", "kg", 30, on_hand=20)
butter = item(db, "Cold", "Butter", "kg", 1, "cs", "1", "", "5", "kg", 40, on_hand=5)
rice = item(db, "Dry", "Rice, jasmine", "kg", 1, "bg", "1", "", "25", "kg", 40, on_hand=30)

def dish(name, section, category=None, station=None, portions=1, price=None, **kw):
    r = db.add_recipe(name, section=section, category=category, station=station,
                      portions=portions, menu_price=price, **kw)
    return r

burger = dish("Cheeseburger", "Mains", "Beef", "Grill", price=16)
db.add_costed_line(burger, beef, 180, "g")
tacos = dish("Beef Tacos", "Mains", "Beef", "Line", price=14)
db.add_costed_line(tacos, beef, 120, "g")
roast = dish("Roast Chicken", "Mains", "Poultry", "Hot", price=19)
db.add_costed_line(roast, chk, 300, "g")
beans = dish("Green Beans", "Sides", "Vegetable", "Line", portions=4)
db.add_costed_line(beans, bean, 400, "g")
db.add_costed_line(beans, butter, 30, "g")
dish("Garlic Rice", "Sides", "Starch", "Line", portions=6)
pie = dish("Apple Pie", "Desserts", "Holiday", "Baking", portions=8)
db.add_costed_line(pie, flour, 500, "g")
db.add_costed_line(pie, butter, 250, "g")
demi = dish("Demi-Glace", "Mains", "Beef", "Prep", portions=20, is_prep=1,
            yield_amount=2000, yield_unit="g")
db.add_costed_line(demi, beef, 1, "kg")
dish("House Vinaigrette", "Other", "Salad", "Prep", portions=30, is_prep=1)
dish("Holiday Ham Tray", "Mains", "Pork", "Hot", portions=40, is_batch=1)
dish("Old Dish From Before", "Other")
db.add_menu_item("Cheeseburger", section="Mains", recipe_id=burger, menu_price=16)
db.add_menu_item("Beef Tacos", section="Mains", recipe_id=tacos, menu_price=14)
db.add_menu_item("Apple Pie", section="Desserts", recipe_id=pie, menu_price=9)

# Recipe Book
def book(name, section, category=None, station=None, portions=1, **kw):
    return db.add_recipe(name, is_uncosted=1, section=section, category=category,
                         station=station, portions=portions, **kw)

b1 = book("Grandma's Beef Stew", "Mains", "Beef", "Hot", 8)
b2 = book("Lemon Tart", "Desserts", "Holiday", "Baking", 8)
b3 = book("Butternut Soup", "Appetizers", "Soup", "Hot", 10)
book("Sourdough Boule", "Sides", "Bread/Pastry", "Baking", 2)
book("Pork Carnitas", "Mains", "Pork", "Hot", 12)
book("Mint Lemonade", "Beverages", "Vegan", "Bar", 6)
for text, amt, unit in (("Green beans, trimmed", 1.5, "kg"), ("Butter", 100, "g"),
                        ("Garlic cloves, sliced", 6, "ea"), ("Chicken stock", 500, "mL")):
    db.add_text_line(b3, text, amt, unit)
db.add_text_line(b3, "Salt and pepper to taste")
db.add_step(b3, "Sweat the garlic in the butter until soft.")
for text, amt, unit in (("Beef chuck, cubed", 2, "kg"), ("Carrots, diced", 500, "g"),
                        ("Onions, diced", 400, "g"), ("Red wine", 750, "mL"),
                        ("Beef stock", 1.5, "L"), ("Tomato paste", 60, "g"),
                        ("Thyme, fresh", 6, "ea")):
    db.add_text_line(b1, text, amt, unit)
db.add_text_line(b1, "Salt and pepper to taste")
db.update_recipe(b1, notes="Contains: Sulfites (wine). Keeps 4 days chilled; freezes well.",
                 cross_contact="Shares the kettle with the milk-based soups.",
                 holding_temp=60, holding_temp_unit="°C")
for i, (t, temp, tm) in enumerate((("Brown the beef in batches in a hot pot.", None, None),
                                   ("Add the vegetables and tomato paste and cook until soft.",
                                    None, (10, "minutes")),
                                   ("Add the wine and stock, cover and braise.", (160, "°C"),
                                    (150, "minutes")))):
    db.add_step(b1, t, temp[0] if temp else None, temp[1] if temp else None,
                tm[0] if tm else None, tm[1] if tm else None)

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 01 Recipe Manager: tabs, # and Category columns (Mains tab)
app.recipe_tab = "Mains"
app.show(RecipeListScreen, "recipe"); pump(app, 20)
shot(app, "01_recipe_manager_tabs_number_category.png")
# 01b Prep tab
scr = app.current
scr.nb.select(scr.TABS.index("Prep")); pump(app, 10)
shot(app, "01b_recipe_manager_prep_tab.png")
# 01c Cost Cards list with the same tabs, sorted by Category (click on the heading)
app.show(RecipeListScreen, "cost"); pump(app, 15)
scr = app.current
scr.nb.select(scr.TABS.index("Mains")); pump(app, 6)
scr.sort_by("category"); pump(app, 10)
shot(app, "01c_cost_cards_tabs_sorted_by_category.png")
# 01d search finds a Category across tabs
app.show(RecipeListScreen, "recipe"); pump(app, 15)
scr = app.current
scr.search_var.set("holiday"); pump(app, 12)
shot(app, "01d_search_finds_category_on_another_tab.png")

# 02 Recipe page header (Recipe view): Station/Portions/Batch Yield/Hold At up with Show units;
#    Category under Station, Section under Portions, the two boxes below
app.show(DishScreen, beans, "recipe"); pump(app, 20)
shot(app, "02_recipe_page_header_rows.png")
# 02b the Category drop-down open
dd = app.current
dd.category_cb.event_generate("<Button-1>", x=5, y=5)
pump(app, 10)
shot(app, "02b_category_dropdown_open.png")
try:
    dd.category_cb.tk.call("ttk::combobox::Unpost", str(dd.category_cb))
except Exception:
    pass
pump(app, 4)

# 03 Prep box ticked: the note, then the list shows the recipe on the Prep tab
dd.prep_var.set(True); dd.toggle_prep(); pump(app, 15)
shot(app, "03a_prep_box_ticked_on_recipe_page.png")
dd.go_back(); pump(app, 20)
shot(app, "03b_recipe_now_on_prep_tab.png")
scr = app.current
scr.nb.select(scr.TABS.index("Sides")); pump(app, 8)
shot(app, "03c_sides_tab_without_it.png")
# put it back
app.show(DishScreen, beans, "recipe"); pump(app, 10)
app.current.prep_var.set(False); app.current.toggle_prep(); pump(app, 6)

# 04 Home with the Recipe Book button
app.show(HomeScreen); pump(app, 20)
shot(app, "04_home_recipe_book_button.png")

# 05 Recipe Book list
app.recipe_tab = None
app.book_tab = "Mains"
app.show(RecipeBookScreen); pump(app, 20)
shot(app, "05_recipe_book_list.png")

# 06 Recipe Book recipe page
app.show(BookScreen, b1, "recipe"); pump(app, 25)
shot(app, "06_recipe_book_recipe_page.png")

# 07 scaled Recipe Book PDF (x2)
p = os.path.join(tmp, "stew_x2.pdf")
pdf.recipe_pdf(db, b1, p, factor=2)
txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
print("   pdf:", [l.strip() for l in txt.splitlines()[:12]])
subprocess.run(["pdftoppm", "-r", "90", "-f", "1", "-l", "1", "-png", "-singlefile", p,
                os.path.join(tmp, "stew")], check=True)
subprocess.run(["convert", os.path.join(tmp, "stew.png"), "-crop", "100%x75%+0+0", "+repage",
                os.path.join(out, "07_scaled_recipe_book_pdf.png")], check=True)

# 07b the Scale dialog on a Recipe Book recipe
from brigadeos.ui_recipes import ScaleDialog  # noqa: E402
sd = ScaleDialog(app.current); pump(app, 15)
sd.main_var.set(sd.labels[0]); sd.on_main(); sd.amount.set("4"); pump(app, 10)
sd.geometry("+80+60"); pump(app, 10)
time.sleep(0.4)
subprocess.run(["import", "-window", hex(sd.winfo_id()), "+repage",
                os.path.join(out, "07b_scale_dialog_recipe_book.png")], check=True)
sd.destroy(); pump(app, 4)

# 08 Inventory and Menu with the # column
app.show(InventoryScreen); pump(app, 25)
inv = app.current
inv.nb.select(1); pump(app, 8)
for t in inv.trees.values():
    t.selection_remove(*t.selection())
shot(app, "08a_inventory_number_column.png")
app.show(MenuScreen); pump(app, 20)
shot(app, "08b_menu_number_column.png")

app.destroy()
print("done", out)
