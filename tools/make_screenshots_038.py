# 0.3.8 screenshots: right-click menus (ingredients, method, inventory), the recipe page with
# only the bottom Add Step, the one standard unit list, pack size presets (case and can), a
# beer item with 1 L + a label net weight, a recipe line in g costing right, the friendly
# message, the clickable SDS List and the baker's % clearing on a typo.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_038.py OUT_DIR   (needs a window manager
# and xdotool, for the real right-clicks)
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


def shot(app, widget, name, extra_w=0, extra_h=0):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(),
         widget.winfo_width() + extra_w, widget.winfo_height() + extra_h,
         os.path.join(out, name))


def pdf_png(src, name):
    stem = os.path.join(out, name[:-4])
    subprocess.run(["pdftoppm", "-png", "-r", "110", "-f", "1", "-l", "1", "-singlefile",
                    src, stem], check=True, timeout=30)


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def xdo(*a):
    subprocess.run(["xdotool", *map(str, a)], check=True)


def right_click(app, tree, iid):
    app.lift(); app.focus_force(); pump(app, 10)
    x0, y0, w, h = tree.bbox(iid)
    x, y = tree.winfo_rootx() + x0 + 40, tree.winfo_rooty() + y0 + h // 2
    xdo("mousemove", x, y); pump(app, 5)
    xdo("click", 3); pump(app, 20)
    return tree._popup


def close_with_click(app):
    xdo("mousemove", app.winfo_rootx() + 600, app.winfo_rooty() + 20); pump(app, 5)
    xdo("click", 1); pump(app, 15)


def post_combo(app, dlg, cb, name):
    dlg.grab_release()
    cb.tk.call("ttk::combobox::Post", str(cb)); pump(app, 10)
    pop = cb.tk.call("ttk::combobox::PopdownWindow", str(cb))
    x0, y0 = dlg.winfo_rootx(), dlg.winfo_rooty()
    ph = int(cb.tk.call("winfo", "rooty", pop)) + int(cb.tk.call("winfo", "height", pop))
    pw = int(cb.tk.call("winfo", "rootx", pop)) + int(cb.tk.call("winfo", "width", pop))
    grab(app, x0, y0, max(dlg.winfo_width(), pw - x0) + 6, max(dlg.winfo_height(), ph - y0) + 6,
         os.path.join(out, name))
    cb.tk.call("ttk::combobox::Unpost", str(cb)); pump(app, 5)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
flour = db.add_item(dict(area="Dry", description="Flour, bread", unit="bag", price=37.5,
                         purchase_weight=25, weight_unit="kg", vendor="Mill Co",
                         pack_size="25 kg bag", par=2, on_hand=1))
salt = db.add_item(dict(area="Dry", description="Salt, kosher", unit="box", price=4.5,
                        purchase_weight=1.36, weight_unit="kg", vendor="Sysco"))
yeast = db.add_item(dict(area="Cold", description="Yeast, fresh", unit="pack", price=3,
                         purchase_weight=500, weight_unit="g", vendor="Sysco"))
lager = db.add_item(dict(area="Bar", description="Lager, 1 L bottle", unit="bottle", price=5,
                         purchase_weight=1, weight_unit="L", pack_size="1 L bottle",
                         net_weight=1150, net_weight_unit="g", vendor="Beer Co"))
stout = db.add_item(dict(area="Bar", description="Stout, 1 L bottle", unit="bottle", price=6,
                         purchase_weight=1, weight_unit="L", pack_size="1 L bottle",
                         vendor="Beer Co"))
oyster = db.add_item(dict(area="Dry", description="Oyster sauce", unit="bottle", price=6,
                          purchase_weight=510, weight_unit="g", pack_size="400 mL bottle",
                          vendor="Asia Foods"))
db.add_item(dict(area="Dry", description="Tomatoes, #10 can", unit="case", pack_count=6,
                 price=45, net_weight=3, net_weight_unit="lb", drained_weight=2,
                 drained_weight_unit="lb", pack_size="Case of #10 cans", vendor="Sysco"))
db.add_item(dict(area="Chemical", description="Clorox Regular Bleach", unit="bottle",
                 vendor="Costco", price=8.99, purchase_weight=3.57, weight_unit="L",
                 sds="https://www.thecloroxcompany.com/wp-content/uploads/2022/08/"
                     "cloroxregular-bleach12015-06-12.pdf"))
db.add_item(dict(area="Chemical", description="Quat sanitizer", unit="each", price=20,
                 vendor="Ecolab", purchase_weight=1, weight_unit="gal", pack_size="1 gal jug",
                 sds="www.example.com/quat-sds.pdf"))
db.add_item(dict(area="Chemical", description="Oven cleaner", unit="each", vendor="Sysco"))
r = db.add_recipe("Beer bread", portions=2, station="Bakery")
main = db.add_costed_line(r, flour, 600, "g")
beer_line = db.add_costed_line(r, lager, 462, "g")
db.add_costed_line(r, salt, 12, "g")
db.add_costed_line(r, yeast, 4, "g")
db.add_text_line(r, "Butter for the tin")
db.update_recipe(r, main_line_id=main)
for t in ("Mix the flour, salt and yeast.", "Add the beer and mix to a shaggy dough.",
          "Knead 8 minutes, rest 1 hour.", "Bake at 220 °C for 35 minutes."):
    db.add_step(r, t)

app = App(db)
app.geometry("1200x760+0+0")
app.after(300, app.quit)
app.mainloop()

from brigadeos.ui_recipes import DishScreen, IngredientDialog  # noqa: E402

# 1-3. Recipe page: only the bottom Add Step; right-click the ingredients and the method
app.show(DishScreen, r, "recipe"); pump(app, 15)
scr = app.current
shot(app, app, "01-recipe-page-only-bottom-add-step.png")
right_click(app, scr.lines, str(beer_line))
shot(app, app, "02-right-click-ingredients.png")
close_with_click(app)
right_click(app, scr.steps, scr.steps.get_children()[1])
shot(app, app, "03-right-click-method.png")
close_with_click(app)

# 4. Inventory: right-click a row
app.show(InventoryScreen); pump(app, 10)
inv = app.current
right_click(app, inv.trees["Dry"], str(flour))
shot(app, app, "04-right-click-inventory.png")
close_with_click(app)

# 5-7. Add Item: the one unit list, pack size presets, a case preset using the Pack Count
ItemDialog(app, "Dry", None, lambda: None); pump(app, 15)
dlg = top_dialog(app)
dlg.geometry("+40+10"); pump(app, 10)
on_hand = [w for w in walk(dlg) if w.winfo_class() == "TCombobox" and
           str(w.cget("textvariable")) == str(dlg.v["unit"])][0]
post_combo(app, dlg, on_hand, "05-unit-dropdown-one-standard-list.png")
post_combo(app, dlg, dlg.pack_cb, "06-pack-size-presets-case-and-can.png")
dlg.v["description"].set("Cola, 12 fl oz cans")
dlg.v["area"].set("Bar")
dlg.v["pack_size"].set("Case of 12 fl oz cans")
dlg.pack_cb.event_generate("<<ComboboxSelected>>"); pump(app, 5)
dlg.v["pack_count"].set("24")
dlg.v["price"].set("12")
pump(app, 10)
shot(app, dlg, "07-case-preset-uses-pack-count.png", extra_h=8)
dlg.destroy(); pump(app, 5)

# 8. Beer item: 1 L bottle with its label net weight
ItemDialog(app, "Bar", db.get_item(lager), lambda: None); pump(app, 15)
dlg = top_dialog(app)
dlg.geometry("+40+10"); pump(app, 10)
shot(app, dlg, "08-beer-item-1L-with-label-net-weight.png", extra_h=8)
dlg.destroy(); pump(app, 5)

# 9-11. Add Ingredient: beer in g costs right; stout without a label weight gets a plain message
app.show(DishScreen, r, "cost"); pump(app, 15)
scr = app.current
scr.lines.selection_set(str(beer_line))
scr.edit_line(); pump(app, 15)
dlg = top_dialog(app)
dlg.geometry("+60+60"); pump(app, 10)
shot(app, dlg, "09-beer-462-g-costs-from-the-label.png", extra_h=8)
dlg.destroy(); pump(app, 5)
shot(app, app, "10-cost-card-beer-bread.png")
IngredientDialog(scr, None); pump(app, 15)
dlg = top_dialog(app)
dlg.item_var.set([l for l in dlg.labels if l.startswith("Stout")][0])
dlg.on_item()
dlg.amount.set("462"); dlg.unit.set("g"); dlg.update_preview()
dlg.geometry("+60+60"); pump(app, 10)
shot(app, dlg, "11-friendly-message-add-label-net-weight.png", extra_h=8)
dlg.destroy(); pump(app, 5)

# 12. Oyster sauce bought by weight, used by the tablespoon (pack size 400 mL bottle)
IngredientDialog(scr, None); pump(app, 15)
dlg = top_dialog(app)
dlg.item_var.set([l for l in dlg.labels if l.startswith("Oyster")][0])
dlg.on_item()
dlg.amount.set("2"); dlg.unit.set("tbsp"); dlg.update_preview()
dlg.geometry("+60+60"); pump(app, 10)
shot(app, dlg, "12-oyster-sauce-by-weight-used-in-tbsp.png", extra_h=8)
dlg.destroy(); pump(app, 5)

# 13-14. SDS: Inventory column says Link; the PDF links are clickable
app.show(InventoryScreen); pump(app, 10)
app.current.nb.select(5); pump(app, 10)
shot(app, app, "13-inventory-sds-column-link.png")
sds_pdf = os.path.join(tmp, "SDS List.pdf")
pdf.sds_list_pdf(db, sds_pdf)
pdf_png(sds_pdf, "14-sds-list-pdf-clickable-links.png")

# 15. Baker's Percentage: a typo clears the old %
from brigadeos.ui_bakers import BakersScreen  # noqa: E402
app.show(BakersScreen); pump(app, 10)
for ln, (n, w) in zip(app.current.lines, [("Flour", "600"), ("Beer", "462"), ("Salt", "1o"),
                                          ("Yeast", "4")]):
    ln["name"].set(n)
    ln["weight"].set(w)
pump(app, 10)
shot(app, app, "15-bakers-typo-clears-old-percent.png")
app.destroy()

# 16. The recipe page in the wider font a Linux Mint desktop has (DejaVu Sans)
import brigadeos.ui as _ui  # noqa: E402
_ui.pick_font = lambda root: "DejaVu Sans"
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.show(DishScreen, r, "recipe"); pump(app, 15)
shot(app, app, "16-recipe-buttons-fit-in-dejavu-sans-1024.png")
app.destroy()

print("wrote", out)
for name in sorted(os.listdir(out)):
    print(" ", name, os.path.getsize(os.path.join(out, name)))
