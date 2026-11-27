# Step 4 screenshots and sample PDFs. Usage: DISPLAY=:5 python3 tools/make_screenshots_step4.py OUT_DIR
import datetime, os, shutil, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
demo = "/tmp/BrigadeOS-demo"
shutil.rmtree(demo, ignore_errors=True)
os.makedirs(demo)
os.environ["BRIGADEOS_DB"] = os.path.join(demo, "brigadeos.db")
subprocess.run([sys.executable, os.path.join(here, "seed_demo.py")], check=True)

from brigadeos import backup, pdf, ui_common  # noqa: E402
from brigadeos.ui import App, HomeScreen, InventoryScreen, ItemDialog  # noqa: E402
from brigadeos.ui_count import CountScreen, OrderScreen  # noqa: E402
from brigadeos.ui_settings import SettingsScreen  # noqa: E402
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

# The chicken thigh example: par 20 lb, 15 lb on hand, vendor sells 40 lb cases.
thighs = [i for i in db.list_items() if i["description"].startswith("Chicken thighs")][0]
db.update_item(thighs["id"], dict(thighs, on_hand=15, par=20, vendor_case_amount=40,
                                  vendor_case_unit="lb"))
# A metric one: 20 kg case on an item counted in kg.
db.add_item(dict(area="Dry", description="Basmati rice, 20 kg sack", vendor="Sample Foods",
                 on_hand=9, unit="kg", par=10, vendor_case_amount=20, vendor_case_unit="kg",
                 price=44, purchase_weight=20, weight_unit="kg"))
# last backup was 9 days ago, so the gentle reminder shows
nine_days = datetime.datetime.now() - datetime.timedelta(days=9)
backup.back_up_now(db, os.path.join(demo, "backups"), now=nine_days)

app.show(HomeScreen); shot(app, app, "01-home-with-backup-reminder.png")
app.show(SettingsScreen); shot(app, app, "02-settings-and-backup-reminder.png")
scr = app.current
scr.back_up_now(); shot(app, app, "03-settings-after-back-up-now.png")

app.show(InventoryScreen)
inv = app.current
inv.nb.select(2); app.update()
tree = inv.trees["Freezer"]
tree.selection_set(tree.get_children()[0])
inv.edit(); app.update(); time.sleep(0.4); app.update()
dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][0]
shot(app, dlg, "04-item-with-case-size-chicken-thighs.png")
dlg.destroy()
inv.nb.select(2); app.update(); shot(app, app, "05-inventory-list-vendor-sells-by.png")
app.show(CountScreen); app.current.nb.select(2); app.update()
t = app.current.trees["Freezer"]; t.selection_set(t.get_children()[0])
shot(app, app, "06-count-screen-to-order-in-cases.png")
app.show(OrderScreen); shot(app, app, "07-order-sheet-chicken-thigh-example.png")

pdf.order_sheet_pdf(db, os.path.join(out, "order-sheet-cases.pdf"))
pdf.count_sheet_pdf(db, os.path.join(out, "count-sheet-cases.pdf"))
app.destroy()
