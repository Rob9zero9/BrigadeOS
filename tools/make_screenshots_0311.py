# 0.3.11 screenshots: simplified Edit Item (Bought As + live preview + drawer +
# House-Made cost), Inventory dollar totals and clean columns, and Cost Card /
# Recipe polish (wider title, ‹ Recipes, Amount, auto Portions, prep toggle).
# Usage: DISPLAY=:84 python3 tools/make_screenshots_0311.py OUT_DIR
# Needs a window manager and ImageMagick "import".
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
from brigadeos.ui_recipes import DishScreen, RecipeListScreen  # noqa: E402
from brigadeos.ui_help import HowToScreen  # noqa: E402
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


def shot_widget(app, widget, name, pad=4):
    grab(app, widget.winfo_rootx() - pad, widget.winfo_rooty() - pad,
         widget.winfo_width() + pad * 2, widget.winfo_height() + pad * 2,
         os.path.join(out, name))


def shot_app(app, name):
    # 1024-wide, tall enough to include the title bar AND the bottom button bar
    # (geometry 1024x768 is the client; the WM title bar sits above it).
    pump(app, 4)
    bottom = app.winfo_rooty() + app.winfo_height() + 6
    grab(app, 0, 0, 1024, min(800, max(768, bottom)), os.path.join(out, name))


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def shot_dialog(app, dlg, name, pad=8):
    pump(app, 8)
    # include a sliver of the window chrome / title bar
    y = max(0, dlg.winfo_rooty() - 28)
    x = max(0, dlg.winfo_rootx() - pad)
    w = dlg.winfo_width() + pad * 2
    h = dlg.winfo_height() + (dlg.winfo_rooty() - y) + pad
    grab(app, x, y, w, h, os.path.join(out, name))


# ---- sample kitchen ----------------------------------------------------------
db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")

# Purchased items (totals stay the already-multiplied purchase_weight)
oyster = db.add_item(dict(
    area="Dry", description="Oyster Sauce", unit="bottle", on_hand=4, par=6,
    pack_count=12, pack_size="bottle", purchase_weight=3000, weight_unit="mL",
    price=36, vendor="Lee Kum Kee", allergens="Wheat, Soy",
    vendor_case_amount=12, vendor_case_unit="bottle"))
db.add_item(dict(
    area="Dry", description="Flour, bread", unit="bag", on_hand=1, par=2,
    pack_count=1, pack_size="bag", purchase_weight=25, weight_unit="kg",
    price=21.50, vendor="Mill Co", allergens="Wheat",
    vendor_case_amount=1, vendor_case_unit="bag"))
# tiny per-gram cost must show as $/kg, never $0.00/g
db.add_item(dict(
    area="Dry", description="Salt, kosher", unit="kg", on_hand=2, par=1,
    pack_count=1, pack_size="box", purchase_weight=1360, weight_unit="g",
    price=4.50, vendor="Sysco"))
db.add_item(dict(
    area="Dry", description="Sugar, white", unit="kg", on_hand=8, par=5,
    pack_count=1, pack_size="bag", purchase_weight=10, weight_unit="kg",
    price=12, vendor="Sysco"))
soy = db.add_item(dict(
    area="Dry", description="Soy Sauce", unit="bottle", on_hand=6, par=4,
    pack_count=6, pack_size="bottle", purchase_weight=6000, weight_unit="mL",
    price=18, vendor="Kikkoman", allergens="Wheat, Soy",
    vendor_case_amount=6, vendor_case_unit="bottle"))
ketchup = db.add_item(dict(
    area="Dry", description="Ketchup", unit="bottle", on_hand=3, par=2,
    pack_count=1, pack_size="bottle", purchase_weight=1000, weight_unit="g",
    price=4, vendor="Sysco"))
mirin = db.add_item(dict(
    area="Dry", description="Mirin", unit="bottle", on_hand=2, par=2,
    pack_count=1, pack_size="bottle", purchase_weight=1000, weight_unit="mL",
    price=12, vendor="Kikkoman"))
# canned item with yield / label net / drained — auto-opens the drawer
db.add_item(dict(
    area="Dry", description="Tomatoes, whole", unit="can", on_hand=8, par=6,
    pack_count=6, pack_size="can", purchase_weight=4776, weight_unit="g",
    price=9, vendor="Sysco",
    vendor_case_amount=1, vendor_case_unit="case",
    yield_pct=85, net_weight=796, net_weight_unit="g",
    drained_weight=480, drained_weight_unit="g"))
sugar = db.conn.execute(
    "SELECT id FROM items WHERE description='Sugar, white'").fetchone()[0]

db.add_item(dict(
    area="Cold", description="Butter, unsalted", unit="kg", on_hand=2, par=1,
    pack_count=36, pack_size="pack", purchase_weight=16.344, weight_unit="kg",
    price=108, vendor="Dairy Co", allergens="Milk"))
db.add_item(dict(
    area="Cold", description="Eggs, large", unit="dozen", on_hand=4, par=3,
    pack_count=15, pack_size="dozen", purchase_weight=15, weight_unit="dozen",
    price=6.5, vendor="Sysco", allergens="Eggs",
    vendor_case_amount=1, vendor_case_unit="case"))
db.add_item(dict(
    area="Freezer", description="Peas, frozen", unit="kg", on_hand=4, par=3,
    pack_count=1, pack_size="bag", purchase_weight=2.5, weight_unit="kg",
    price=5, vendor="Sysco"))
db.add_item(dict(
    area="Bar", description="Lime Juice", unit="bottle", on_hand=3, par=4,
    pack_count=1, pack_size="bottle", purchase_weight=1000, weight_unit="mL",
    price=6, vendor="Monin",
    yield_pct=100, net_weight=1000, net_weight_unit="g"))

# House-Made: Okonomiyaki Sauce from a recipe with a clean per-kg cost
rid = db.add_recipe("Okonomiyaki Sauce", station="Saucier",
                    cogs_pct=30, menu_price=8, prepared_by="Chef")
db.update_recipe(rid, serving_size=10, serving_unit="g",
                 yield_amount=440, yield_unit="g", yield_is_manual=1,
                 cross_contact="Shared blender and spoons with sesame and wheat sauces. "
                 "Wash and sanitise the blender before an allergy order.")
# 70 g ketchup ($4 / 1000 g) + 115 mL soy ($18 / 6000 mL) + 80 mL mirin ($12 / 1000 mL)
# + 80 g sugar ($12 / 10 kg) + 95 mL oyster ($36 / 3000 mL)
# ≈ 0.28 + 0.345 + 0.96 + 0.096 + 1.14 = $2.821 / 440 g = $6.41/kg
db.add_costed_line(rid, ketchup, 70, "g")
db.add_costed_line(rid, soy, 115, "mL")
db.add_costed_line(rid, mirin, 80, "mL")
db.add_costed_line(rid, sugar, 80, "g")
db.add_costed_line(rid, oyster, 95, "mL")
purchase.sync_auto_portions(db, rid)
for text, temp, tu, tm, tmu in (
        ("Whisk the ketchup, soy sauce, mirin and sugar until the sugar dissolves.",
         None, None, None, None),
        ("Stir in the oyster sauce and taste; add a splash of mirin if it needs shine.",
         None, None, None, None),
        ("Bottle and label. Hold refrigerated.", 4, "°C", None, None)):
    db.add_step(rid, text, temp, tu, tm, tmu)
sauce = db.add_item(dict(
    area="House-Made", description="Okonomiyaki Sauce", unit="kg",
    recipe_id=rid, on_hand=1.2))

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 1. Edit Item collapsed: Oyster Sauce bought-as + live preview + Allergens
app.show(InventoryScreen); pump(app, 12)
ItemDialog(app, "Dry", db.get_item(oyster), lambda: None); pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+16+24"); pump(app, 12)
shot_dialog(app, dlg, "01-edit-item-oyster-sauce-collapsed.png")
dlg.destroy(); pump(app, 5)

# 2. Edit Item expanded drawer: Yield %, Label Net Weight, Drained Weight
tom = db.conn.execute(
    "SELECT id FROM items WHERE description='Tomatoes, whole'").fetchone()[0]
ItemDialog(app, "Dry", db.get_item(tom), lambda: None); pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+16+8"); pump(app, 12)
shot_dialog(app, dlg, "02-edit-item-drawer-expanded.png")
dlg.destroy(); pump(app, 5)

# 3. Linked House-Made: live calculated cost in the locked Cost Per box
ItemDialog(app, "House-Made", db.get_item(sauce), lambda: None); pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+16+40"); pump(app, 12)
shot_dialog(app, dlg, "03-edit-item-house-made-linked-cost.png")
dlg.destroy(); pump(app, 5)

# 4. Inventory: dollar totals, clean Vendor Sells By, clean Price per Unit
app.show(InventoryScreen); pump(app, 16)
# Dry tab is first; clear any selection
scr = app.current
tree = scr.trees["Dry"]
tree.selection_remove(*tree.selection())
pump(app, 8)
shot_app(app, "04-inventory-dollar-totals-and-clean-columns.png")

# 8. Recipe Manager with Inventory › (captured after Inventory so the window is ready)
app.show(RecipeListScreen, "recipe"); pump(app, 16)
if hasattr(app.current, "tree"):
    app.current.tree.selection_remove(*app.current.tree.selection())
pump(app, 8)
shot_app(app, "08-recipe-manager-inventory-button.png")

# 5. Cost Card (normal dish)
app.show(DishScreen, rid, "cost"); pump(app, 20)
app.current.lines.selection_remove(*app.current.lines.selection())
pump(app, 8)
shot_app(app, "05-cost-card-okonomiyaki-sauce.png")

# 6. Cost Card with Prep / sub-recipe on
app.current.prep_var.set(True)
app.current.toggle_prep()
pump(app, 12)
app.current.lines.selection_remove(*app.current.lines.selection())
shot_app(app, "06-cost-card-prep-sub-recipe.png")

# 7. Recipe view: ‹ Recipes, wider title, Cross-contact, bottom buttons
app.show(DishScreen, rid, "recipe"); pump(app, 20)
app.current.steps.selection_remove(*app.current.steps.selection())
app.current.lines.selection_remove(*app.current.lines.selection())
pump(app, 8)
shot_app(app, "07-recipe-view-recipes-back-cross-contact.png")

# 9. How to Use: Edit Item walkthrough + the full embedded screenshot
app.show(HowToScreen); pump(app, 20)
scr = app.current
heading = None
def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)
for w in walk(scr.page):
    if w.winfo_class() == "Label" and w.cget("text") == "Inventory and the Edit Item box":
        heading = w
        break
scr.update(); pump(app, 6)
page_h = max(scr.page.winfo_reqheight(), 1)
canvas_h = scr.canvas.winfo_height()
head_y = heading.winfo_y() if heading is not None else 0
img_top = scr.edit_item_text.winfo_rooty() - scr.page.winfo_rooty()
img_bot = img_top + scr.edit_item_text.winfo_height() + 16
# Prefer the heading at the top when the picture still fits; otherwise
# keep the whole picture in view with as much of the walkthrough as will fit.
if img_bot - head_y <= canvas_h:
    top = max(0, head_y - 8)
else:
    top = max(0, img_bot - canvas_h)
    # If that cuts a walkthrough line, snap up to the start of that line
    # so the first visible sentence is whole (the picture still fits).
    def labels(w):
        if w.winfo_class() == "Label":
            yield w
        for c in w.winfo_children():
            yield from labels(c)
    for lab in labels(scr.page):
        y, hgt = lab.winfo_y(), lab.winfo_height()
        if y < top < y + hgt:
            top = max(0, y)
            break
scr.canvas.yview_moveto(top / page_h)
pump(app, 10)
shot_app(app, "09-help-edit-item.png")

app.destroy()
print("done", out)
