# 0.3.7 screenshots: Baker's weights-first, bar item pack size, chemical item and SDS List PDF,
# Settings currency (won), a cost card in won (screen and PDF), narrow Inventory, small icons.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_037.py OUT_DIR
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


def pdf_png(src, name):
    """Page 1 of a PDF as a PNG (pdftoppm, 110 dpi)."""
    stem = os.path.join(out, name[:-4])
    subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1", "-singlefile",
                    src, stem], check=True, timeout=30)


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
db.add_item(dict(area="Bar", description="Vodka, well", unit="btl", price=30,
                 purchase_weight=750, weight_unit="mL", pour_size=1.5, pour_unit="fl oz",
                 pack_size="750 mL bottle"))
db.add_item(dict(area="Bar", description="Lager, draft", unit="half keg", price=120,
                 purchase_weight=15.5, weight_unit="gal", pour_size=16, pour_unit="fl oz",
                 pack_size="Half keg (15.5 gal)", par=2, on_hand=1))
db.add_item(dict(area="Bar", description="Red wine, house", unit="btl", price=9,
                 purchase_weight=750, weight_unit="mL", pour_size=6, pour_unit="fl oz",
                 vendor="Wine Co"))
bleach = db.add_item(dict(area="Chemical", description="Clorox Regular Bleach", unit="L",
                          vendor="Costco", price=8.99, purchase_weight=3.57, weight_unit="L",
                          sds="https://www.thecloroxcompany.com/wp-content/uploads/2022/08/"
                              "cloroxregular-bleach12015-06-12.pdf"))
db.add_item(dict(area="Chemical", description="Quat sanitizer", unit="each", price=20,
                 vendor="Ecolab", purchase_weight=1, weight_unit="gal", pack_size="1 gal jug",
                 sds="https://example.com/quat-sds.pdf"))
db.add_item(dict(area="Chemical", description="Dish machine detergent", unit="each",
                 vendor="Ecolab", sds="sds/dish-detergent.pdf"))       # attached in 0.3.6
db.add_item(dict(area="Chemical", description="Oven cleaner", unit="each", vendor="Sysco"))

app = App(db)
app.geometry("1200x760+0+0")
app.after(300, app.quit)
app.mainloop()

# 1. Baker's Percentage: Derrek's dough, typed as weights; % works out as you type
from brigadeos.ui_bakers import BakersScreen  # noqa: E402
app.show(BakersScreen); app.update()
for ln, (n, w) in zip(app.current.lines, [("Flour", "600"), ("Beer", "462"), ("Salt", "12"),
                                          ("Yeast", "4")]):
    ln["name"].set(n)
    ln["weight"].set(w)
app.update()
shot(app, app, "01-bakers-weights-first.png")
app.current.lines[2]["weight"].set("1o"); app.update()
shot(app, app, "02-bakers-plain-error.png")
app.current.lines[2]["weight"].set("12"); app.update()

# 2. Bar item: pick "1 L bottle" and Purchase Weight or Volume fills itself
ItemDialog(app, "Bar", None, lambda: None)
app.update(); time.sleep(0.35)
dlg = top_dialog(app)
dlg.v["description"].set("Vodka, premium")
dlg.v["unit"].set("btl")
dlg.v["vendor"].set("Liquor Barn")
dlg.v["pack_size"].set("1 L bottle")
dlg.pack_cb.event_generate("<<ComboboxSelected>>")
dlg.v["price"].set("32")
dlg.v["pour_size"].set("1.5")
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "03-bar-item-1L-bottle-fills-volume.png", extra_h=8)
# the unit list for Purchase Weight or Volume (weights and volumes only)
cb = [w for w in dlg.body.winfo_children() if w.winfo_class() == "Frame"]
units_cb = None
def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)
for w in walk(dlg):
    if w.winfo_class() == "TCombobox" and str(w.cget("textvariable")) == str(dlg.v["weight_unit"]):
        units_cb = w
dlg.grab_release()
units_cb.tk.call("ttk::combobox::Post", str(units_cb))
app.update(); time.sleep(0.3)
pop = units_cb.tk.call("ttk::combobox::PopdownWindow", str(units_cb))
px, py = app.winfo_pointerxy()
x0, y0 = dlg.winfo_rootx(), dlg.winfo_rooty()
popw = app.nametowidget(pop) if False else None
ph = int(units_cb.tk.call("winfo", "rooty", pop)) + int(units_cb.tk.call("winfo", "height", pop))
grab(app, x0, y0, dlg.winfo_width(), max(dlg.winfo_height(), ph - y0) + 6,
     os.path.join(out, "04-bar-item-purchase-units-list.png"))
units_cb.tk.call("ttk::combobox::Unpost", str(units_cb))
dlg.destroy(); app.update()

# 3. Chemical item: starts in L, SDS is one web link box
ItemDialog(app, "Chemical", None, lambda: None)
app.update(); time.sleep(0.35)
dlg = top_dialog(app)
dlg.v["description"].set("Clorox Regular Bleach")
dlg.v["vendor"].set("Costco")
dlg.v["unit"].set("L")
dlg.v["sds"].set("https://www.thecloroxcompany.com/wp-content/uploads/2022/08/"
                 "cloroxregular-bleach12015-06-12.pdf")
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "05-chemical-item-new-starts-in-L.png", extra_h=8)
dlg.destroy(); app.update()
ItemDialog(app, "Chemical", db.get_item(bleach), lambda: None)
app.update(); time.sleep(0.35)
dlg = top_dialog(app)
dlg.geometry("+40+20"); app.update(); time.sleep(0.2)
shot(app, dlg, "06-chemical-item-sds-link.png", extra_h=8)
dlg.destroy(); app.update()

# 4. Inventory > Chemical tab with Export SDS List, and the PDF it makes
app.show(InventoryScreen); app.update()
inv = app.current
inv.nb.select(5); app.update()
sds_pdf = os.path.join(tmp, "SDS List.pdf")
inv.export_sds(sds_pdf); app.update()
shot(app, app, "07-inventory-export-sds-list-button.png")
pdf_png(sds_pdf, "08-sds-list-pdf.png")

# 5. Narrow screen: Inventory Bar tab at 1024 px scrolls sideways
app.geometry("1004x678+0+0"); app.update(); time.sleep(0.3)
inv.nb.select(4); app.update()
shot(app, app, "09-inventory-bar-1024-scrollbar.png")
app.geometry("1200x760+0+0"); app.update(); time.sleep(0.3)

# 6. Settings: currency won
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
ui_common.CONFIRM_ANSWER = True
app.show(SettingsScreen); app.update()
app.current.cur_var.set("₩"); app.current.change_currency(); app.update()
shot(app, app, "10-settings-currency-won.png")

# 7. A cost card in won (on screen and the PDF)
pork = db.add_item(dict(area="Cold", description="Pork belly", unit="kg", price=18950,
                        purchase_weight=1, weight_unit="kg", vendor="Gunsan Meat",
                        yield_pct=95))
kimchi = db.add_item(dict(area="Cold", description="Kimchi, aged", unit="kg", price=8900,
                          purchase_weight=1, weight_unit="kg"))
tofu = db.add_item(dict(area="Cold", description="Tofu, firm", unit="each", price=1500))
onion = db.add_item(dict(area="Cold", description="Onions, yellow", unit="kg", price=3000,
                         purchase_weight=1, weight_unit="kg", yield_pct=89))
gochu = db.add_item(dict(area="Dry", description="Gochugaru", unit="kg", price=25000,
                         purchase_weight=1, weight_unit="kg"))
r = db.add_recipe("Kimchi jjigae", portions=4, menu_price=12000)
main = db.add_costed_line(r, kimchi, 600, "g")
db.add_costed_line(r, pork, 300, "g")
db.add_costed_line(r, tofu, 1, "each")
db.add_costed_line(r, onion, 150, "g")
db.add_costed_line(r, gochu, 15, "g")
db.add_text_line(r, "Water", 800, "ml")
db.update_recipe(r, main_line_id=main)
from brigadeos.ui_recipes import DishScreen  # noqa: E402
app.show(DishScreen, r, "cost"); app.update(); time.sleep(0.3)
shot(app, app, "11-cost-card-won.png")
cc_pdf = os.path.join(tmp, "Kimchi jjigae cost card.pdf")
pdf.cost_card_pdf(db, r, cc_pdf)
pdf_png(cc_pdf, "12-cost-card-won-pdf.png")
app.show(InventoryScreen); app.update()
app.current.nb.select(1); app.update()
shot(app, app, "13-inventory-cold-won.png")
app.destroy()

# 8. The small icons, as drawn, and 8x bigger so the pixels show
from PIL import Image  # noqa: E402
icon_dir = os.path.join(root, "brigadeos", "assets", "icon")
sizes = (16, 24, 32, 48)
W = sum(s * 6 for s in sizes) + 20 * (len(sizes) + 1)
sheet = Image.new("RGBA", (W, 48 * 6 + 110), (238, 240, 242, 255))
x = 20
for s in sizes:
    im = Image.open(os.path.join(icon_dir, f"brigadeos-{s}.png")).convert("RGBA")
    sheet.alpha_composite(im.resize((s * 6, s * 6), Image.NEAREST), (x, 20))
    sheet.alpha_composite(im, (x, 48 * 6 + 50))
    x += s * 6 + 20
sheet.save(os.path.join(out, "14-icons-16-24-32-48.png"))

print("wrote", out)
for name in sorted(os.listdir(out)):
    print(" ", name, os.path.getsize(os.path.join(out, name)))
