# 0.3.3 screenshots.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_033.py OUT_DIR
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import units, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, InventoryScreen, ItemDialog  # noqa: E402
from brigadeos.ui_help import HowToScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, ScaleDialog  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def grab(app, x, y, w, h, path):
    for _ in range(5):
        app.update()
    time.sleep(0.5)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", f"{int(w)}x{int(h)}+{int(x)}+{int(y)}",
                    "+repage", path], check=True, timeout=20)


def shot(app, widget, name, extra_w=0, extra_h=0, dest=None):
    grab(app, widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_width() + extra_w,
         widget.winfo_height() + extra_h, os.path.join(dest or out, name))


def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()

flour = db.add_item(dict(area="Dry", description="Flour All purpose", vendor="Custom Foods",
                         unit="kg", price=1.50, on_hand=5, par=8))
yeast = db.add_item(dict(area="Dry", description="Yeast", unit="g", price=0.05))
oil = db.add_item(dict(area="Dry", description="Olive Oil", unit="g", price=0.012))
salt = db.add_item(dict(area="Dry", description="Sea Salt", unit="g", price=0.002))
r = db.add_recipe("Ciabatta", portions=1, station="Bakery")
db.update_recipe(r, serving_size=100, serving_unit="g", q_factor_pct=8, cogs_pct=32,
                 menu_price=5.75, yield_unit="g", yield_is_manual=0, prepared_by="Derrek")
main = db.add_costed_line(r, flour, 600, "g")
db.add_costed_line(r, yeast, 4, "g")
db.add_costed_line(r, oil, 25, "g")
db.add_costed_line(r, salt, 6, "g")
db.add_text_line(r, "Water", 450, "g")
db.set_main_line(r, main)

# 1. Scale box: Flour 600 g -> 1000 g, yield 1,808 g
app.show(DishScreen, r, "cost")
scr = app.current
ScaleDialog(scr); app.update(); time.sleep(0.3)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+80+40")
dlg.amount.set("1000"); dlg.unit.set("g")
app.update(); time.sleep(0.2); app.update()
shot(app, dlg, "01-scale-ciabatta-600g-to-1000g.png")
dlg.destroy()

# 2. Cost Card with Water $0.00 / covered by Q-factor, automatic yield
app.show(DishScreen, r, "cost"); app.update(); time.sleep(0.3); app.update()
shot(app, app, "02-cost-card-water-q-factor-auto-yield.png")

# 3. Recipe view, batch yield automatic (crop the field row)
app.show(DishScreen, r, "recipe"); app.update(); time.sleep(0.3); app.update()
shot(app, app, "03-recipe-batch-yield-automatic.png")

# 4. Inventory edit: On hand drop-down, full master list including each
app.show(InventoryScreen)
inv = app.current
inv.nb.select(0)
ItemDialog(app, "Dry", db.get_item(flour), lambda: None); app.update(); time.sleep(0.3)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+40+10"); app.update()
on_hand = [c for c in walk(dlg) if c.winfo_class() == "TCombobox"
           and tuple(c.cget("values")) == tuple(units.MASTER_UNITS)][0]
on_hand.set("kg")
dlg.tk.call("ttk::combobox::Post", str(on_hand))
app.update(); time.sleep(0.5); app.update()
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(), dlg.winfo_width() + 20,
     min(dlg.winfo_height() + 280, 760 - dlg.winfo_rooty()),
     os.path.join(out, "04-on-hand-unit-list-full.png"))
dlg.tk.call("ttk::combobox::Unpost", str(on_hand))

# 5. Vendor sells by, same full list (shift the dialog up so the list is on screen)
dlg.geometry("+40+-220"); app.update(); time.sleep(0.2)
case_cb = dlg.case_cb
case_cb.set("each")
dlg.tk.call("ttk::combobox::Post", str(case_cb))
app.update(); time.sleep(0.5); app.update()
# crop around the vendor combo and its open list
cx, cy = case_cb.winfo_rootx(), case_cb.winfo_rooty()
grab(app, max(0, dlg.winfo_rootx()), max(0, cy - 30), 520, 420,
     os.path.join(out, "05-vendor-sells-by-unit-list-full.png"))
dlg.tk.call("ttk::combobox::Unpost", str(case_cb))
dlg.destroy()

# 6. Tutorial: scaling (binder / base unchanged) and House-Made bread
app.show(HowToScreen); app.update()
# scroll to the Scaling / House-Made region
app.current.canvas.yview_moveto(0.50); app.update(); time.sleep(0.3); app.update()
shot(app, app, "06-tutorial-scaling-and-house-made.png")
app.destroy()
print("ok")
