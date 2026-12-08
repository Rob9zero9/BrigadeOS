# 0.3.15 screenshots: Total line Metric vs U.S., Settings unit box, Add Item with a blank On Hand,
# scaled PDF Portions header, Set Main Item star + gray hint (and cleared), Baker's % redesign.
# Usage: DISPLAY=:77 python3 tools/make_screenshots_0315.py OUT_DIR   (needs a window manager)
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.join(here, "..")
sys.path.insert(0, root)
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
tmp = tempfile.mkdtemp()
os.environ["BRIGADEOS_DB"] = os.path.join(tmp, "demo.db")

from brigadeos import pdf, purchase, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, ItemDialog  # noqa: E402
from brigadeos.ui_bakers import BakersScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen  # noqa: E402
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def grab(app, x, y, w, h, path):
    pump(app, 6)
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage", path],
                   check=True, timeout=20)
    print(" ", os.path.basename(path))


def shot_app(app, name, h=768):
    pump(app, 4)
    grab(app, 0, 0, 1024, h, os.path.join(out, name))


def top_dialog(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]


def shot_dialog(app, dlg, name):
    pump(app, 10)
    time.sleep(0.45)
    app.update()
    subprocess.run(["import", "-window", hex(dlg.winfo_id()), "+repage",
                    os.path.join(out, name)], check=True, timeout=20)
    print(" ", name, f"{dlg.winfo_width()}x{dlg.winfo_height()}")


def item(db, area, desc, unit, count, pack, cc, cu, size, su, price, **kw):
    d = dict(area=area, description=desc, unit=unit)
    d.update(purchase.store_bought_as(count, pack, size, su, price, case_count=cc, case_unit=cu))
    d.update(kw)
    return db.add_item(d)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
tom = item(db, "Dry", "Tomatoes, whole peeled", "cn", 1, "cs", "6", "#10 cn", "2890", "g", 29.50,
           on_hand=4, par=12, vendor="Sysco", drained_weight=1750, drained_weight_unit="g")
beer = item(db, "Bar", "Lager, bottled", "btl", 1, "cs", "24", "btl", "355", "mL", 35,
            on_hand=30, par=48, vendor="Local Brewery")
for d in ("Bread flour", "Water", "Salt", "Instant yeast", "Olive oil", "Sugar"):
    item(db, "Dry", d, "kg", 1, "bg", "1", "", "10", "kg", 12, on_hand=5)
beef = item(db, "Cold", "Beef, ground", "kg", 1, "pk", "1", "", "2", "kg", 16, on_hand=3)
tort = item(db, "Dry", 'Tortillas, flour 10"', "pk", 1, "cs", "12", "pk", "10", "ea", 30, on_hand=10)
cheese = item(db, "Cold", "Cheddar, sliced", "slc", 4, "blk", "160", "slc", "", "", 64, on_hand=300)
tacos = db.add_recipe("Beef Tacos", portions=1, menu_price=14, station="Line")
l_beef = db.add_costed_line(tacos, beef, 120, "g")
db.add_costed_line(tacos, tort, 3, "ea")
db.add_costed_line(tacos, cheese, 2, "slc")
soup = db.add_recipe("Black Bean Soup", portions=12, station="Soup", serving_size=300,
                     serving_unit="g", yield_amount=3600, yield_unit="g")
db.add_costed_line(soup, tom, 1, "cn")

app = App(db)
app.geometry("1024x768+0+0")
app.after(300, app.quit)
app.mainloop()
app.geometry("1024x768+0+0")
pump(app, 10)

# 01 Total line: Metric (default) and U.S.
for system, name in (("Metric", "01a_total_line_metric.png"), ("U.S.", "01b_total_line_us.png")):
    db.set_display_system(system)
    ItemDialog(app, "Dry", db.get_item(tom), lambda: None)
    pump(app, 16)
    dlg = top_dialog(app)
    dlg.geometry("+40+10"); pump(app, 10)
    print("   ", system, "->", dlg.preview.cget("text"))
    shot_dialog(app, dlg, name)
    dlg.destroy(); pump(app, 5)
db.set_display_system("Metric")

# 02 Settings: the unit-system box (shown on U.S.)
db.set_display_system("U.S.")
app.show(SettingsScreen); pump(app, 20)
shot_app(app, "02_settings_units.png")
db.set_display_system("Metric")

# 03 Add Item: On Hand (and Par) start blank
ItemDialog(app, "Dry", None, lambda: None)
pump(app, 16)
dlg = top_dialog(app)
dlg.geometry("+40+10"); pump(app, 10)
shot_dialog(app, dlg, "03_add_item_on_hand_blank.png")
dlg.destroy(); pump(app, 5)

# 04 Scaled PDF (x2): Portions shows base portions x factor (Black Bean Soup 12 -> 24)
p = os.path.join(tmp, "soup_x2.pdf")
pdf.cost_card_pdf(db, soup, p, factor=2)
txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
print("   pdf:", [l.strip() for l in txt.splitlines() if "Portions" in l])
subprocess.run(["pdftoppm", "-r", "90", "-f", "1", "-l", "1", "-png", "-singlefile", p,
                os.path.join(tmp, "soup")], check=True)
subprocess.run(["convert", os.path.join(tmp, "soup.png"), "-crop", "100%x42%+0+0", "+repage",
                os.path.join(out, "04_scaled_pdf_portions_header.png")], check=True)

# 05/06 Cost Card: Set Main Item stars the ingredient (gray hint); the same button clears it
app.show(DishScreen, tacos, "cost"); pump(app, 20)
scr = app.current
scr.lines.selection_set(str(l_beef)); pump(app, 6)
scr.set_main(); pump(app, 10)
shot_app(app, "05_set_main_item_star_and_hint.png")
scr.set_main(); pump(app, 10)
shot_app(app, "06_set_main_item_cleared_by_same_button.png")

# 07 Baker's %: the redesign
app.show(BakersScreen); pump(app, 20)
b = app.current
rows = [("Bread flour", 1000), ("Water", 650), ("Salt", 20), ("Instant yeast", 10),
        ("Olive oil", 40), ("Sugar", 30)]
for ln, (n, w) in zip(b.lines, rows):
    ln["name"].set(n); ln["weight"].set(str(w))
b.count.set("12"); b.recipe_name.set("Pizza Dough"); pump(app, 15)
time.sleep(0.3); pump(app, 10)
shot_app(app, "07a_bakers_collapsed.png")
b.math_btn.invoke(); pump(app, 12)
shot_app(app, "07b_bakers_math_open.png")
b.math_btn.invoke(); pump(app, 8)
b.help_btn.invoke(); pump(app, 14)
w = b.help_win
w.geometry("+60+40"); pump(app, 8)
shot_dialog(app, w, "07c_bakers_how_it_works_popup.png")
w.destroy(); pump(app, 5)
# 07d the export block: a name that is not in Inventory
b.lines[6]["name"].set("Malt syrup"); b.lines[6]["weight"].set("15"); pump(app, 12)


def snap_and_close():
    grab(app, 0, 0, 1024, 768, os.path.join(out, "07d_bakers_export_blocked.png"))
    subprocess.run(["xdotool", "key", "Return"])


app.after(900, snap_and_close)
b.export()
pump(app, 10)
# 07e a clean export (all names in Inventory) lands in House-Made
b.lines[6]["name"].set(""); b.lines[6]["weight"].set(""); pump(app, 10)
app.after(900, lambda: subprocess.run(["xdotool", "key", "Return"]))
rid = b.export()
print("   exported recipe", rid, "house item:", db.house_item_for_recipe(rid)["area"])

app.destroy()
print("done", out)
