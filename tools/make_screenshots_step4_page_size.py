# Retake cost card and order sheet after page size moved to Settings only.
# Usage: DISPLAY=:5 python3 tools/make_screenshots_step4_page_size.py OUT_DIR
import os, shutil, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
demo = "/tmp/BrigadeOS-demo-pagesize"
shutil.rmtree(demo, ignore_errors=True)
os.makedirs(demo)
os.environ["BRIGADEOS_DB"] = os.path.join(demo, "brigadeos.db")
subprocess.run([sys.executable, os.path.join(here, "seed_demo.py")], check=True)

from brigadeos import ui_common  # noqa: E402
from brigadeos.ui import App  # noqa: E402
from brigadeos.ui_count import OrderScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def shot(app, widget, name):
    for _ in range(5):
        app.update()
    time.sleep(0.4)
    app.update()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    w, h = widget.winfo_width(), widget.winfo_height()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage",
                    os.path.join(out, name)], check=True, timeout=20)


app = App()
app.geometry("1200x760+20+20")
app.after(300, app.quit); app.mainloop()
db = app.db

# Same chicken-thigh example as the other step-4 shots
thighs = [i for i in db.list_items() if i["description"].startswith("Chicken thighs")][0]
db.update_item(thighs["id"], dict(thighs, on_hand=15, par=20, vendor_case_amount=40,
                                  vendor_case_unit="lb"))
db.add_item(dict(area="Dry", description="Basmati rice, 20 kg sack", vendor="Sample Foods",
                 on_hand=9, unit="kg", par=10, vendor_case_amount=20, vendor_case_unit="kg",
                 price=44, purchase_weight=20, weight_unit="kg"))

wedge = [r for r in db.list_recipes() if r["name"] == "Wedge salad"][0]["id"]
app.show(DishScreen, wedge, "cost")
shot(app, app, "08-cost-card-no-page-size.png")
app.show(OrderScreen)
shot(app, app, "09-order-sheet-no-page-size.png")
app.destroy()
