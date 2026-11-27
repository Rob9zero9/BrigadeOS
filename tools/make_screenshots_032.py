# 0.3.2 screenshots (and the picture bundled with the tutorial page).
# Usage: DISPLAY=:5 python3 tools/make_screenshots_032.py OUT_DIR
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
from brigadeos.ui import App, InventoryScreen  # noqa: E402
from brigadeos.ui_help import HowToScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, RecipeListScreen, ScaleDialog  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def grab(app, x, y, w, h, path):
    for _ in range(5):
        app.update()
    time.sleep(0.5)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", path],
                   check=True, timeout=20)


def shot(app, widget, name, extra_w=0, extra_h=0, dest=None):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width() + extra_w,
         widget.winfo_height() + extra_h, os.path.join(dest or out, name))


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit); app.mainloop()

beans = db.add_item(dict(area="Dry", description="Green beans", vendor="Custom Foods",
                         unit="case", on_hand=1, pack_count=6, pack_size="#10 can", price=45,
                         net_weight=3, net_weight_unit="lb", drained_weight=2,
                         drained_weight_unit="lb", par=3, yield_pct=100))
chicken = db.add_item(dict(area="Cold", description="Chicken thigh", vendor="Valley Foods",
                           unit="kg", purchase_weight=10, weight_unit="kg", price=62))
oil = db.add_item(dict(area="Dry", description="Canola oil", vendor="Custom Foods", unit="L",
                       price=6.5))
eggs = db.add_item(dict(area="Cold", description="Eggs", vendor="Valley Foods", unit="each",
                        price=0.3))
r = db.add_recipe("Fried chicken", station="Fry", portions=8)
db.add_costed_line(r, chicken, 2, "lb")
db.add_costed_line(r, oil, 2, "cup")
db.add_costed_line(r, eggs, 3, "each")
db.add_text_line(r, "Water", 750, "ml")
db.add_text_line(r, "Salt and pepper to taste")

# 1. Scale box: main item 2 lb scaled to 5 kg, with the preview
app.show(DishScreen, r, "cost")
scr = app.current
ScaleDialog(scr); app.update(); time.sleep(0.3)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+160+60")
dlg.main_var.set(dlg.labels[0]); dlg.on_main()
dlg.amount.set("5"); dlg.unit.set("kg")
app.update()
shot(app, dlg, "01-scale-box-lb-to-kg-preview.png")
dlg.destroy()

# 2. A unit drop-down open, showing the whole master list (Add item > On hand)
app.show(InventoryScreen)
inv = app.current
inv.nb.select(0)
inv.add(); app.update(); time.sleep(0.3); app.update()
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+40+10")
app.update()
def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)


from brigadeos import rules  # noqa: E402
unit_cb = [c for c in walk(dlg) if c.winfo_class() == "TCombobox"
           and tuple(c.cget("values")) == tuple(rules.UNITS)][0]
unit_cb.set("kg")
dlg.tk.call("ttk::combobox::Post", str(unit_cb))
app.update(); time.sleep(0.5); app.update()
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(), dlg.winfo_width() + 20,
     dlg.winfo_height() + 120, os.path.join(out, "02-unit-dropdown-master-list.png"))
dlg.tk.call("ttk::combobox::Unpost", str(unit_cb))
dlg.destroy()

# 2b. The Add uncosted line unit list: the whole master list, including can
app.show(DishScreen, r, "recipe")
app.current.add_text(); app.update(); time.sleep(0.3)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+200+60")
dlg.text.set("Water"); dlg.amount.set("750"); dlg.unit.set("ml")
app.update()
dlg.tk.call("ttk::combobox::Post", str(dlg.unit_cb))
app.update(); time.sleep(0.5); app.update()
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(), dlg.winfo_width() + 20,
     dlg.winfo_height() + 330, os.path.join(out, "02b-uncosted-line-unit-list-all-17.png"))
dlg.tk.call("ttk::combobox::Unpost", str(dlg.unit_cb))
dlg.destroy()
app.show(InventoryScreen)
inv = app.current
inv.nb.select(0)

# 3. Price box with the currency sign and two decimals (and the bundled tutorial picture)
inv.add(); app.update(); time.sleep(0.3); app.update()
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
fill = dict(description="Green beans", on_hand="1", unit="case", vendor="Custom Foods",
            pack_count="6", pack_size="#10 can", price="45.00", net_weight="3",
            net_weight_unit="lb", drained_weight="2", drained_weight_unit="lb", par="3",
            yield_pct="100")
for k, v in fill.items():
    dlg.v[k].set(v)
dlg.geometry("+40+10")
app.update()
shot(app, dlg, "03-price-box-with-currency.png")
shot(app, dlg, "add-item-green-beans.png", dest=os.path.join(root, "brigadeos", "assets"))
dlg.destroy()
app.update()

# 4. New recipe popup (Recipe Manager)
app.show(RecipeListScreen, "recipe")
app.update()


def snap_popup():
    pops = [w for w in walk(app) if w.winfo_class() == "Toplevel"]
    if not pops:
        app.after(200, snap_popup)
        return
    p = pops[0]
    p.geometry("+300+250")
    app.update()
    time.sleep(0.4)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop",
                    f"{p.winfo_width() + 4}x{p.winfo_height() + 4}+{p.winfo_rootx()}+"
                    f"{p.winfo_rooty()}", "+repage", os.path.join(out, "04-new-recipe-popup.png")],
                   check=True, timeout=20)
    p.destroy()


app.after(600, snap_popup)
app.current.new()
app.update()
# Recipe Manager list with the New recipe button
shot(app, app, "05-recipe-manager-new-recipe-button.png")
app.show(HowToScreen)
app.current.canvas.yview_moveto(0.35); app.update()
shot(app, app, "06-tutorial-units-and-scaling.png")
app.destroy()
print("ok")
