# 0.3.5 screenshots.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_035.py OUT_DIR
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
from brigadeos.ui import App, ItemDialog  # noqa: E402
from brigadeos.ui_help import HowToScreen  # noqa: E402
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
db.add_item(dict(area="Dry", description="Yeast", unit="g", price=0.05,
                 purchase_weight=200, weight_unit="g"))
app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()

# 1. Add item: first field focused (Storage area), ready for Up/Down between boxes
ItemDialog(app, "Dry", None, lambda: None)
app.update(); time.sleep(0.35)
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
dlg.geometry("+40+30")
app.update(); time.sleep(0.2)
shot(app, dlg, "01-add-item-arrows-between-boxes.png", extra_h=8)
dlg.destroy(); app.update()

# 2. Tutorial "Moving around" keys section
app.show(HowToScreen)
app.update(); time.sleep(0.3)
page = app.current
# scroll until the Moving around heading is in view
canvas = page.canvas
target = None
for w in page.page.winfo_children():
    try:
        if w.winfo_class() == "Label" and w.cget("text") == "Moving around":
            target = w
            break
    except Exception:
        pass
if target is not None:
    page.update()
    y = target.winfo_y()
    frac = max(0, y / max(page.page.winfo_height(), 1))
    canvas.yview_moveto(min(frac, 0.85))
    app.update(); time.sleep(0.3)
shot(app, app, "02-tutorial-moving-around.png")
app.destroy()
print("wrote", out)
for name in sorted(os.listdir(out)):
    print(" ", name, os.path.getsize(os.path.join(out, name)))
