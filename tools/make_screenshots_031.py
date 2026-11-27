# 0.3.1 screenshots and the bundled tutorial picture.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_031.py OUT_DIR
import os, shutil, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import ui_common  # noqa: E402
from brigadeos.ui import App, HomeScreen, InventoryScreen  # noqa: E402
from brigadeos.ui_help import EXAMPLE_IMAGE, HowToScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, IngredientDialog  # noqa: E402
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def grab(app, x, y, w, h, path):
    for _ in range(5):
        app.update()
    time.sleep(0.5)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", path],
                   check=True, timeout=20)


def shot(app, widget, name, extra_h=0, dest=None):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width(),
         widget.winfo_height() + extra_h, os.path.join(dest or out, name))


from brigadeos.db import Database  # noqa: E402
db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit); app.mainloop()

# --- the green beans item (the worked example in the tutorial) ---
beans = db.add_item(dict(area="Dry", description="Green beans", vendor="Custom Foods",
                         unit="case", on_hand=1, pack_count=6, pack_size="#10 can", price=45,
                         net_weight=3, net_weight_unit="lb", drained_weight=2,
                         drained_weight_unit="lb", par=3, yield_pct=100))
db.add_item(dict(area="Dry", description="Slivered almonds", vendor="Custom Foods", unit="lb",
                 on_hand=4, purchase_weight=5, weight_unit="lb", price=32, par=2))
db.add_item(dict(area="Cold", description="Butter", vendor="Valley Dairy", unit="lb",
                 on_hand=10, purchase_weight=1, weight_unit="lb", price=4.5))
r = db.add_recipe("Green bean almondine", station="Sauté", portions=8)
db.add_costed_line(r, beans, 1, "can")
db.add_costed_line(r, db.list_items()[-1]["id"] if False else
                   [i for i in db.list_items() if i["description"] == "Butter"][0]["id"], 4, "oz")
for t, temp, tm in (("Drain the green beans and pat them dry.", None, None),
                    ("Brown the butter in a wide pan over medium heat, then toast the almonds "
                     "until golden. Keep them moving so they do not scorch.", 175, 4),
                    ("Add the beans, season, and toss until hot through.", None, 3),
                    ("Plate hot and finish with the toasted almonds.", None, None)):
    db.add_step(r, t, temp, "°C" if temp else None, tm, "minutes" if tm else None)

# 1. Add item dialog, filled in correctly (also the tutorial's bundled picture)
app.show(InventoryScreen)
inv = app.current
inv.nb.select(0)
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
shot(app, dlg, "03-add-item-dialog-green-beans.png")
shot(app, dlg, "add-item-green-beans.png", dest=os.path.join(root, "brigadeos", "assets"))
dlg.destroy()

# 2. Add ingredient: the unit list for green beans
app.show(DishScreen, r, "cost")
scr = app.current
scr.add_costed(); app.update(); time.sleep(0.3)
idlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
idlg.geometry("+200+120")
labels = idlg.labels
idlg.item_var.set([l for l in labels if l.startswith("Green beans")][0])
idlg.on_item()
idlg.amount.set("2")
idlg.unit.set("lb")
idlg.update_preview()
app.update()
idlg.tk.call("ttk::combobox::Post", str(idlg.unit_cb))
app.update(); time.sleep(0.4); app.update()
grab(app, idlg.winfo_rootx(), idlg.winfo_rooty(), idlg.winfo_width() + 20,
     idlg.winfo_height() + 190, os.path.join(out, "02-add-ingredient-unit-list-green-beans.png"))
idlg.tk.call("ttk::combobox::Unpost", str(idlg.unit_cb))
idlg.destroy()

# 3. Method with the right-click menu, at 1024x768
app.show(DishScreen, r, "recipe")
scr = app.current
app.update()
scr.select_step(scr.steps.get_children()[1])
app.update()
bbox = scr.steps.bbox(scr.steps.get_children()[1])
menu = scr.build_step_menu(scr.steps.get_children()[1])
mx = scr.steps.winfo_rootx() + 160
my = scr.steps.winfo_rooty() + bbox[1] + 40
menu.post(mx, my)
app.update(); time.sleep(0.4); app.update()
shot(app, app, "01-method-right-click-menu.png")
menu.unpost()
app.update()
shot(app, app, "01b-method-add-step-visible-1024x768.png")

# 4. Settings with the currency box, and the tutorial
app.show(SettingsScreen); shot(app, app, "05-settings-currency-changeable.png")
app.show(HomeScreen); shot(app, app, "06-home-menu-new-order.png")
app.show(HowToScreen); shot(app, app, "04-tutorial-top.png")
app.current.canvas.yview_moveto(0.55); app.update()
shot(app, app, "04b-tutorial-example.png")
app.current.canvas.yview_moveto(1.0); app.update()
shot(app, app, "04c-tutorial-bottom.png")
app.destroy()
print("window ok")
