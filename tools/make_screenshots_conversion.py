# Conversion Quick Reference review screenshots.
# Usage: DISPLAY=:5 python3.12 tools/make_screenshots_conversion.py OUT_DIR [WIDTHxHEIGHT] [SUFFIX]
# SUFFIX is added before .png, e.g. -1366 for the wider shots.
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["BRIGADEOS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")

from brigadeos import ui_common  # noqa: E402
from brigadeos.db import Database  # noqa: E402
from brigadeos.ui import App, InventoryScreen  # noqa: E402
ui_common.HEADLESS_DIALOGS = True


def pump(app, n=10, pause=0.02):
    for _ in range(n):
        app.update()
        time.sleep(pause)


def shot(app, name, geom):
    pump(app, 8)
    time.sleep(0.4)
    app.update()
    w, h, x, y = geom.split("+")[0].split("x") + geom.split("+")[1:]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size",
                    "1920x1200", "-i", os.environ["DISPLAY"], "-frames:v", "1", "-vf",
                    f"crop={w}:{h}:{x}:{y}", os.path.join(out, name.replace(".png", suffix + ".png"))], check=True, timeout=30)
    print(" ", name)


size = sys.argv[2] if len(sys.argv) > 2 else "1024x768"
suffix = sys.argv[3] if len(sys.argv) > 3 else ""
db = Database()
db.set_currency("$")
app = App(db)
app.geometry(size + "+0+0")
app.geometry("+0+0")
pump(app, 30)
app.show(InventoryScreen)
pump(app)
scr = app.current
# the Tools menu open, to show the new entry
scr.tools_btn.update()
m = scr.tools_menu
try:
    m.post(scr.tools_btn.winfo_rootx(), scr.tools_btn.winfo_rooty() + scr.tools_btn.winfo_height())
except Exception as e:
    print(e)
pump(app)
shot(app, "01-inventory-tools-menu.png", "700x260+0+0")
m.unpost()
pump(app)
scr.open_conversions()
pump(app)
cs = app.current
sw, sh = [int(v) for v in size.split("x")]
full = f"{sw}x{sh + 40}+0+0"
cs.nb.select(1)
shot(app, "02-baking-dry-goods.png", full)
cs.nb.select(2)
shot(app, "03-herbs-spices.png", full)
cs.nb.select(5)
shot(app, "04-starches-formulas.png", full)
cs.search_var.set("butter")
shot(app, "05-search-butter.png", full)
cs.search_var.set("")
cs.nb.select(0)
shot(app, "06-basics.png", full)
cs.nb.select(4)
dt = cs.trees["Dairy & Eggs"]; dt.see(dt.get_children()[-1])
shot(app, "07-dairy-eggs-bottom.png", full)
def pick(sec, item):
    t = cs.trees[sec]
    for iid in t.get_children():
        if t.set(iid, "item") == item:
            t.selection_set(iid)
            t.see(iid)
            return
cs.nb.select(1)
pump(app)
pick("Baking & Dry Goods", "Salt table")
shot(app, "08-baking-long-note-selected.png", full)
cs.nb.select(4)
pump(app)
pick("Dairy & Eggs", "Large egg white and yolk")
shot(app, "09-dairy-long-note-selected.png", full)

# Pans & Scoops tab: each section, plus a noted row selected so the box shows the note
def pick_pan(sec, col, value):
    t = cs.pan_trees[sec]
    for iid in t.get_children():
        if t.set(iid, col) == value:
            t.selection_set(iid)
            t.see(iid)
            return
cs.nb.select(len(cs.nb.tabs()) - 1)
pump(app)
cs.show_pan_section("Hotel Pans")
shot(app, "10-pans-hotel-pans.png", full)
pick_pan("Hotel Pans", "item", "Long half, shallow (shotgun pan)")
shot(app, "11-pans-hotel-noted-row-selected.png", full)
cs.pan_trees["Hotel Pans"].selection_remove(*cs.pan_trees["Hotel Pans"].selection())
hp = cs.pan_trees["Hotel Pans"]; hp.see(hp.get_children()[-1])
shot(app, "12-pans-hotel-bottom.png", full)
cs.show_pan_section("Sheet Trays")
pump(app)
pick_pan("Sheet Trays", "size_in", "3 x 2")
shot(app, "13-pans-sheet-trays-noted-row-selected.png", full)
cs.pan_trees["Sheet Trays"].selection_remove(*cs.pan_trees["Sheet Trays"].selection())
shot(app, "14-pans-sheet-trays.png", full)
cs.show_pan_section("Scoops")
shot(app, "15-pans-scoops.png", full)
pick_pan("Hotel Pans", "item", "Sixth, deep")
cs.show_pan_section("Hotel Pans")
hp.see(cs.pan_trees["Hotel Pans"].selection()[0])
shot(app, "16-pans-sixth-deep-noted-row-selected.png", full)
cs.search_var.set("scoop")
shot(app, "17-search-scoop.png", full)
cs.search_var.set("")
app.destroy()
