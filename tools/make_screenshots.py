# Drives the real app on the current X display and saves PNGs of each screen.
# Usage: DISPLAY=:5 python3 tools/make_screenshots.py OUT_DIR   (uses a throwaway demo DB)
import os, subprocess, sys, tempfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["BRIGADEOS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")
subprocess.run([sys.executable, os.path.join(here, "seed_demo.py")], check=True)

from brigadeos.ui import App, HomeScreen, InventoryScreen, ItemDialog  # noqa: E402


def shot(app, widget, name):
    app.update_idletasks(); app.update()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    w, h = widget.winfo_width(), widget.winfo_height()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}", "+repage",
                    os.path.join(out, name)], check=True, timeout=20)


app = App()
app.geometry("1100x680+20+20")
for _ in range(20):
    app.update(); 
import time; time.sleep(0.6); app.update()
shot(app, app, "01-home.png")

app.show(InventoryScreen); app.update(); time.sleep(0.4)
inv = app.current
shot(app, app, "02-inventory-dry-low-highlight.png")
inv.nb.select(1); app.update(); shot(app, app, "03-inventory-cold.png")
inv.nb.select(3); app.update(); shot(app, app, "04-inventory-house-made.png")

# Edit dialog on a purchased item (Dry > tomatoes)
inv.nb.select(0); app.update()
tree = inv.trees["Dry"]
iid = [i for i in tree.get_children() if "Tomatoes" in tree.item(i, "values")[0]][0]
tree.selection_set(iid)
from brigadeos import ui_common
ui_common.HEADLESS_DIALOGS = True
inv.edit(); app.update(); time.sleep(0.5); app.update()
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
shot(app, dlg, "05-edit-item-purchased.png")
dlg.destroy()

# Add dialog, House-Made (tab 3)
inv.nb.select(3); app.update()
inv.add(); app.update(); time.sleep(0.5); app.update()
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
shot(app, dlg, "06-add-item-house-made.png")
dlg.destroy()
app.destroy()
