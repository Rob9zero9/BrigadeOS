# 0.3.19 review screenshots: crimson logo, bold row line, Meat Cuts, Chef's Notes,
# Portion Calculator (3 modes + the math) and the Portion Plan PDF.
# Usage: DISPLAY=:5 python3.12 tools/make_screenshots_0319.py OUT_DIR
import datetime, os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
sys.path.insert(0, os.path.join(here, "..", "tests"))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["BRIGADEOS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")

from brigadeos import portions, ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, InventoryScreen  # noqa: E402
from test_0319_portions import sample_recipes  # noqa: E402
ui_common.HEADLESS_DIALOGS = True
W, H = 1024, 768


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def shot(app, name, w=None, h=None, x=0, y=0):
    pump(app, 8)
    time.sleep(0.4)
    app.update()
    # the whole window, title bar included (it can be a little taller than asked for)
    w = w or app.winfo_rootx() + app.winfo_width() + 2
    h = h or app.winfo_rooty() + app.winfo_height() + 2
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size",
                    "1920x1200", "-i", os.environ["DISPLAY"], "-frames:v", "1", "-vf",
                    f"crop={w}:{h}:{x}:{y}", os.path.join(out, name)], check=True, timeout=30)
    print(" ", name)


db = Database()
db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
db.set_display_system("U.S.")
ids = sample_recipes(db)
app = App(db)
app.geometry(f"{W}x{H}+0+0")
pump(app, 30)
shot(app, "01-home-crimson-OS.png")

app.show(InventoryScreen)
pump(app)
app.current.open_conversions()
pump(app, 20)
cs = app.current
tree = cs.trees["Basics"]
kids = tree.get_children()
tree.selection_set(kids[3])
tree.see(kids[3])
focus = ui_common.focus_list(tree)
shot(app, "02-conversion-bold-row-line.png")

cs.nb.select(len(cs.trees) + 1)
cs.show_meat_species("Beef")
pump(app, 10)
t = cs.meat_trees["Beef"]
t.selection_set(t.get_children()[6])
shot(app, "03-meat-cuts-beef-top.png")

cs.show_meat_species("Lamb")
pump(app, 10)
t = cs.meat_trees["Lamb"]
iid = next(i for i in t.get_children() if t.set(i, "item") == "208D")
t.selection_set(iid)
t.see(t.get_children()[0])
shot(app, "04-meat-cuts-lamb-A-E-ranges.png")
iid = next(i for i in t.get_children() if t.set(i, "item") == "2703")
t.selection_set(iid)
t.see(iid)
shot(app, "05-meat-cuts-lamb-variety-meats-em-dashes.png")

cs.search_var.set("lamb rack")
pump(app, 10)
shot(app, "06-meat-cuts-search-lamb-rack.png")
cs.search_var.set("109a")
pump(app, 10)
shot(app, "07-meat-cuts-search-109A.png")
cs.search_var.set("")
pump(app, 6)

from brigadeos.ui_chef_notes import open_chef_notes  # noqa: E402
win = open_chef_notes(app, today=datetime.date(2026, 12, 16))
win.geometry("620x500+380+150")
win.text.insert("1.0", "Dec 15, 2026: Lamb racks from the purveyor run small, order 204 "
                       "in range C.\n\nDec 14, 2026: Chili for 120 fits in 3 half deep "
                       "pans, keep 1 extra.")
win.new_note()
win.text.insert("insert", "Order 109A for the Friday banquet. Sample note.")
pump(app, 10)
win.search_var.set("order")
pump(app, 10)
shot(app, "08-chef-notes-window.png")
win.close()
pump(app)

from brigadeos.ui_recipes import RecipeListScreen  # noqa: E402
app.show(RecipeListScreen, "recipe")
pump(app, 10)
scr = app.current
tab = next(t for t in scr.TABS if "Batch" in t)
scr.nb.select(scr.TABS.index(tab))
pump(app)
scr.tree.selection_set(str(ids["lasagna"]))
pump(app)
shot(app, "09-recipe-manager-portion-calculator-button.png")

from brigadeos.ui_portions import PortionCalculatorScreen  # noqa: E402
app.show(PortionCalculatorScreen, ids["cordon"])
pump(app, 10)
c = app.current
c.guests_var.set("120")
pump(app, 6)
c.mode_cb.focus_set()
shot(app, "10-portion-calc-each.png")

app.show(PortionCalculatorScreen, ids["lasagna"])
pump(app, 10)
c = app.current
c.guests_var.set("120")
c.mode_var.set(portions.MODE_LABELS[portions.PAN])
c.served_var.set("6")
pump(app, 6)
shot(app, "11-portion-calc-pan-cuts.png")
pdf_path = os.path.join(out, "Sample Lasagna batch - Portion Plan.pdf")
c.write_pdf(pdf_path)

app.show(PortionCalculatorScreen, ids["mash"])
pump(app, 10)
c = app.current
c.guests_var.set("120")
c.mode_var.set(portions.MODE_LABELS[portions.SCOOP])
pump(app, 4)
c.pan_var.set("Half medium (12 x 10 x 4)")
c.scoop_var.set("#8 scoop = 4 fl oz")
c.served_var.set("6")
c.net_var.set("10")
pump(app, 6)
shot(app, "12-portion-calc-scoop-weight.png")
c.math_btn.invoke()
pump(app, 6)
shot(app, "13-portion-calc-show-me-the-math.png")
c.right.canvas.yview_moveto(1.0)
pump(app, 6)
shot(app, "14-portion-calc-show-me-the-math-scrolled.png")
app.destroy()
subprocess.run(["pdftoppm", "-png", "-r", "80", "-f", "1", "-l", "1", pdf_path,
                os.path.join(out, "15-portion-plan-pdf-page1")], check=True)
print("  15-portion-plan-pdf-page1-1.png")
