# 0.3.4 screenshots.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_034.py OUT_DIR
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
from brigadeos.ui import App  # noqa: E402
from brigadeos.ui_help import HowToScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, IngredientDialog  # noqa: E402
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


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
for name, area, unit, price in (
        ("Tomatoes, whole", "Cold", "g", 0.4),
        ("Thyme", "Dry", "g", 0.2),
        ("Flour All purpose", "Dry", "kg", 1.5),
        ("Salt", "Dry", "g", 0.05),
        ("Apples", "Cold", "kg", 2),
        ("Diced tomatoes", "Cold", "g", 0.35),
        ("Bottled water", "Dry", "L", 0.8),
        ("Tortilla", "Dry", "each", 0.3),
):
    db.add_item(dict(area=area, description=name, unit=unit, price=price))
r = db.add_recipe("Salsa", portions=8, station="Cold")
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()

app.show(DishScreen, r, "recipe")
app.update(); time.sleep(0.3)

# 1. Add ingredient, typed 't', list showing T-first matches
IngredientDialog(app.current, None)
app.update(); time.sleep(0.3)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+80+80")
app.update()
dlg.item_cb.focus_set()
dlg.item_cb.delete(0, "end")
dlg.item_cb.insert(0, "t")
dlg.item_cb._refresh_filter()
app.update(); time.sleep(0.4); app.update()
# include the open list below the dialog
pop, _lb = ui_common._combo_popdown(dlg.item_cb)
h = dlg.winfo_height() + 280
if pop:
    try:
        if int(dlg.tk.call("winfo", "ismapped", pop)):
            h = max(h, (int(dlg.tk.call("winfo", "rooty", pop)) +
                        int(dlg.tk.call("winfo", "height", pop))) - dlg.winfo_rooty() + 8)
    except Exception:
        pass
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(), dlg.winfo_width() + 24, h,
     os.path.join(out, "01-add-ingredient-type-t.png"))

# 2. Narrowed to 'tom'
dlg.item_cb.delete(0, "end")
dlg.item_cb.insert(0, "tom")
dlg.item_cb._refresh_filter()
app.update(); time.sleep(0.4); app.update()
grab(app, dlg.winfo_rootx(), dlg.winfo_rooty(), dlg.winfo_width() + 24,
     dlg.winfo_height() + 140,
     os.path.join(out, "02-add-ingredient-type-tom.png"))
try:
    dlg.tk.call("ttk::combobox::Unpost", str(dlg.item_cb))
except Exception:
    pass
dlg.destroy()

# 3. Tutorial: Type to find an item
app.show(HowToScreen); app.update()
app.current.canvas.yview_moveto(0.38); app.update(); time.sleep(0.3); app.update()
shot(app, app, "03-tutorial-type-to-search.png")
app.destroy()
print("ok")
