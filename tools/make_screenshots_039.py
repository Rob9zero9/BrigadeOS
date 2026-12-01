# 0.3.9 screenshots: the Home menu order, Edit Item (Allergens under Description, the Pack
# Size help line and its standard drop-down, the Big 9 list), the Inventory Allergens column,
# the recipe page (Contains: line, cross-contact note above Step 1, tighter Method rows), the
# cost card and the printed recipe, Settings with CAD / AUD / NZD, and the 24/32/48 px icon.
# Usage: DISPLAY=:83 python3 tools/make_screenshots_039.py OUT_DIR   (needs a window manager,
# ImageMagick "import" and poppler "pdftoppm")
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import pdf, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, HomeScreen, InventoryScreen, ItemDialog  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def grab(app, x, y, w, h, path):
    pump(app, 5)
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop",
                    f"{int(w)}x{int(h)}+{int(x)}+{int(y)}", "+repage", path],
                   check=True, timeout=20)
    print(" ", os.path.basename(path))


def shot(app, widget, name, extra_w=0, extra_h=0):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(),
         widget.winfo_width() + extra_w, widget.winfo_height() + extra_h,
         os.path.join(out, name))


def pdf_png(src, name):
    stem = os.path.join(out, name[:-4])
    subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1", "-singlefile",
                    src, stem], check=True, timeout=30)
    print(" ", name)


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def post_combo(app, dlg, cb, name):
    dlg.grab_release()
    cb.tk.call("ttk::combobox::Post", str(cb)); pump(app, 10)
    pop = cb.tk.call("ttk::combobox::PopdownWindow", str(cb))
    x0, y0 = dlg.winfo_rootx(), dlg.winfo_rooty()
    top = min(y0, int(cb.tk.call("winfo", "rooty", pop)))
    ph = int(cb.tk.call("winfo", "rooty", pop)) + int(cb.tk.call("winfo", "height", pop))
    pw = int(cb.tk.call("winfo", "rootx", pop)) + int(cb.tk.call("winfo", "width", pop))
    grab(app, x0, top, max(dlg.winfo_width(), pw - x0) + 6,
         max(dlg.winfo_height() + y0, ph) - top + 6, os.path.join(out, name))
    cb.tk.call("ttk::combobox::Unpost", str(cb)); pump(app, 5)


# ---- sample kitchen ------------------------------------------------------------------
db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
bread = db.add_item(dict(area="Dry", description="Sourdough loaf", unit="each", price=4.5,
                         purchase_weight=1, weight_unit="each", vendor="Mill Co",
                         allergens="Wheat", par=6, on_hand=8))
db.add_item(dict(area="Dry", description="Flour, bread", unit="bag", price=37.5,
                 purchase_weight=25, weight_unit="kg", vendor="Mill Co", pack_size="bag",
                 allergens="Wheat", par=2, on_hand=1))
db.add_item(dict(area="Dry", description="Salt, kosher", unit="box", price=4.5,
                 purchase_weight=1.36, weight_unit="kg", vendor="Sysco"))
db.add_item(dict(area="Dry", description="Tahini", unit="each", price=9, pack_count=1,
                 pack_size="jar", purchase_weight=454, weight_unit="g", vendor="Asia Foods",
                 allergens="Sesame"))
cheddar = db.add_item(dict(area="Cold", description="Cheddar, sharp", unit="kg", price=14,
                           purchase_weight=1, weight_unit="kg", vendor="Dairy Co",
                           allergens="Milk", par=2, on_hand=3))
butter = db.add_item(dict(area="Cold", description="Butter, unsalted", unit="case",
                          pack_count=36, pack_size="pack", price=108, purchase_weight=1,
                          weight_unit="case", vendor="Dairy Co", allergens="Milk",
                          net_weight=454, net_weight_unit="g", par=1, on_hand=2))
yolk = db.add_item(dict(area="Cold", description="Egg yolks, liquid", unit="each", price=7,
                        purchase_weight=1, weight_unit="kg", vendor="Sysco",
                        allergens="Eggs"))
mustard = db.add_item(dict(area="Cold", description="Dijon mustard", unit="each", price=6,
                           purchase_weight=1, weight_unit="kg", vendor="Sysco",
                           allergens="Mustard"))
oil = db.add_item(dict(area="Dry", description="Canola oil", unit="each", price=30,
                       purchase_weight=16, weight_unit="L", vendor="Sysco"))
db.add_item(dict(area="Cold", description="Shrimp, 16/20", unit="case", pack_count=5,
                 pack_size="bag", price=80, purchase_weight=1, weight_unit="case",
                 vendor="Ocean Co", allergens="Shellfish"))
db.add_item(dict(area="Bar", description="Cola, 355 mL cans", unit="case", pack_count=24,
                 pack_size="can", price=12, purchase_weight=8520, weight_unit="mL",
                 vendor="Beverage Co"))
aioli_r = db.add_recipe("Dijon aioli", portions=10, station="Garde manger")
db.add_costed_line(aioli_r, yolk, 60, "g")
db.add_costed_line(aioli_r, mustard, 30, "g")
db.add_costed_line(aioli_r, oil, 500, "mL")
aioli = db.add_item(dict(area="House-Made", description="Dijon aioli", unit="kg",
                         recipe_id=aioli_r))
r = db.add_recipe("Grilled cheese", portions=2, station="Grill")
main = db.add_costed_line(r, bread, 2, "each")
db.add_costed_line(r, cheddar, 120, "g")
db.add_costed_line(r, butter, 20, "g")
db.add_costed_line(r, aioli, 30, "g")
db.add_text_line(r, "Pickles on the side")
db.update_recipe(r, main_line_id=main, cross_contact="Shared flat-top grill with fish and "
                 "shellfish. Clean and sanitise the grill before cooking an allergy order.")
for t, temp, tu, tm, tmu in (
        ("Butter one side of each slice.", None, None, None, None),
        ("Spread aioli on the other side and layer the cheddar.", None, None, None, None),
        ("Grill butter side down until golden and the cheese melts.", 180, "°C", 4, "minutes"),
        ("Rest 1 minute, cut on the diagonal.", None, None, 1, "minutes")):
    db.add_step(r, t, temp, tu, tm, tmu)

app = App(db)
app.geometry("1200x760+0+0")
app.after(300, app.quit)
app.mainloop()

# 1. Home menu order
app.show(HomeScreen); pump(app, 15)
shot(app, app, "01-home-menu-order.png")

# 2-4. Edit Item: Allergens under Description, the Pack Count / Pack Size help line, the
# standard Pack Size drop-down, and the Big 9 list
app.show(InventoryScreen); pump(app, 10)
ItemDialog(app, "Cold", db.get_item(butter), lambda: None); pump(app, 15)
dlg = top_dialog(app)
dlg.geometry("+20+10"); pump(app, 10)
shot(app, dlg, "02-edit-item-allergens-under-description-and-pack-help.png")
post_combo(app, dlg, dlg.pack_cb, "03-pack-size-standard-unit-drop-down.png")
dlg.grab_release()
mb = [w for w in dlg.allergen_entry.master.winfo_children()
      if w.winfo_class() == "TMenubutton"][0]
dlg.allergen_menu.post(mb.winfo_rootx(), mb.winfo_rooty() + mb.winfo_height())
pump(app, 10)
m = dlg.allergen_menu
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(),
     max(dlg.winfo_width(), m.winfo_rootx() + m.winfo_width() - dlg.winfo_rootx()) + 6,
     max(dlg.winfo_height(), m.winfo_rooty() + m.winfo_height() - dlg.winfo_rooty()) + 6,
     os.path.join(out, "04-allergens-big-9-pick-list.png"))
m.unpost(); pump(app, 5)
dlg.destroy(); pump(app, 5)

# 5. Inventory: the Allergens column
app.show(InventoryScreen); pump(app, 10)
app.current.nb.select(1); pump(app, 10)
shot(app, app, "05-inventory-allergens-column.png")

# 6-7. Recipe page and cost card
from brigadeos.ui_recipes import DishScreen, RecipeListScreen  # noqa: E402
app.show(DishScreen, r, "recipe"); pump(app, 20)
app.current.steps.selection_remove(*app.current.steps.selection())
app.current.lines.selection_remove(*app.current.lines.selection())
pump(app, 10)
shot(app, app, "06-recipe-contains-line-cross-contact-and-tight-method-rows.png")
app.show(DishScreen, r, "cost"); pump(app, 20)
app.current.lines.selection_remove(*app.current.lines.selection())
shot(app, app, "07-cost-card-contains-line.png")
app.show(RecipeListScreen, "recipe"); pump(app, 15)
shot(app, app, "08-recipe-manager-allergens-column.png")

# 9-10. Printed recipe and cost card
p1 = os.path.join(tmp, "recipe.pdf")
pdf.recipe_pdf(db, r, p1)
pdf_png(p1, "09-printed-recipe-contains-and-cross-contact.png")
p2 = os.path.join(tmp, "cost.pdf")
pdf.cost_card_pdf(db, r, p2)
pdf_png(p2, "10-printed-cost-card-contains-and-cross-contact.png")

# 11. Settings: CAD / AUD / NZD
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
db.set_currency("CAD")
app.show(SettingsScreen); pump(app, 15)
cb = app.current.cur_cb
cb.tk.call("ttk::combobox::Post", str(cb)); pump(app, 10)
shot(app, app, "11-settings-currency-cad-aud-nzd.png")
cb.tk.call("ttk::combobox::Unpost", str(cb)); pump(app, 5)
shot(app, app, "11b-settings-currency-cad-chosen.png")

# 12. Narrow screen: Edit Item still fits 1024 x 768 with the new rows
app.geometry("1024x740+0+0"); pump(app, 10)
app.show(InventoryScreen); pump(app, 10)
ItemDialog(app, "Bar", None, lambda: None); pump(app, 15)
dlg = top_dialog(app)
dlg.geometry("+0+0"); pump(app, 10)
grab(app, 0, 0, 1024, 768, os.path.join(out, "12-add-item-fits-1024x768.png"))
dlg.destroy()
app.destroy()

# 13. The icon at 24, 32 and 48 px: actual size on a dark taskbar, and blown up 8x
# (nearest pixel) next to 0.3.8's, so the crisper edges are easy to see.
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
icon_dir = os.path.join(root, "brigadeos", "assets", "icon")
old_dir = os.path.join(tmp, "old-icons")
os.makedirs(old_dir, exist_ok=True)
for s in (24, 32, 48):
    data = subprocess.run(["git", "-C", root, "show",
                           f"v0.3.8-beta:brigadeos/assets/icon/brigadeos-{s}.png"],
                          capture_output=True).stdout
    if data:
        open(os.path.join(old_dir, f"{s}.png"), "wb").write(data)
try:
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 15)
    small = ImageFont.truetype("DejaVuSans.ttf", 13)
except OSError:
    font = small = ImageFont.load_default()
W, H = 1100, 640
img = Image.new("RGBA", (W, H), (243, 244, 246, 255))
d = ImageDraw.Draw(img)
d.text((20, 14), "BrigadeOS icon, 0.3.9: crisper at 24, 32 and 48 px", fill=(43, 46, 51), font=font)
# taskbar strip at real size
d.rectangle((20, 46, W - 20, 46 + 64), fill=(45, 45, 48, 255))
x = 40
for s in (24, 32, 48):
    im = Image.open(os.path.join(icon_dir, f"brigadeos-{s}.png")).convert("RGBA")
    img.paste(im, (x, 46 + (64 - s) // 2), im)
    d.text((x + s + 8, 46 + 24), f"{s} px", fill=(230, 230, 230), font=small)
    x += s + 90
d.text((x + 20, 46 + 24), "actual size on a dark taskbar (like Linux Mint)",
       fill=(200, 200, 200), font=small)
# enlarged: new (top row) and 0.3.8 (bottom row)
y0 = 130
for row, (title, folder, fmt) in enumerate((("0.3.9 (new)", icon_dir, "brigadeos-{}.png"),
                                             ("0.3.8 (before)", old_dir, "{}.png"))):
    y = y0 + row * 250
    d.text((20, y), title + "  -  enlarged (24 px x8, 32 px x6, 48 px x4), every pixel a square",
           fill=(43, 46, 51),
           font=font)
    x = 20
    for s, k in ((24, 8), (32, 6), (48, 4)):
        path = os.path.join(folder, fmt.format(s))
        if os.path.exists(path):
            im = Image.open(path).convert("RGBA").resize((s * k, s * k), Image.NEAREST)
            img.paste(im, (x, y + 26), im)
        d.text((x, y + 26 + s * k + 4), f"{s} x {s}", fill=(122, 135, 148), font=small)
        x += s * k + 60
img.save(os.path.join(out, "13-icon-24-32-48-preview.png"))
print("  13-icon-24-32-48-preview.png")
