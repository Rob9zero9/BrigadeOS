# Step 3 screenshots and sample PDFs. Usage: DISPLAY=:5 python3 tools/make_screenshots_step3.py OUT_DIR
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["BRIGADEOS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")
subprocess.run([sys.executable, os.path.join(here, "seed_demo.py")], check=True)

from brigadeos import pdf, ui_common  # noqa: E402
from brigadeos.ui import App  # noqa: E402
from brigadeos.ui_count import CountScreen, OrderScreen  # noqa: E402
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
# extra sample items: a fractional on-hand (rounds up) and an item with no vendor
db.add_item(dict(area="Dry", description="Olive oil", vendor="Sample Foods", on_hand=0.4,
                 unit="gal", par=3, price=38))
db.add_item(dict(area="Dry", description="Parchment sheets", on_hand=1.5, unit="case", par=3,
                 price=40))
db.add_item(dict(area="Dry", description="Kosher salt", vendor="Sample Foods", on_hand=3,
                 unit="each", par=2, price=4))

shot(app, app, "01-home-count-and-order-on.png")
app.show(CountScreen)
scr = app.current
scr.nb.select(0); app.update()
tree = scr.trees["Dry"]
first = tree.get_children()[0]
tree.selection_set(first)
shot(app, app, "02-inventory-count-dry.png")
scr.nb.select(1); app.update(); shot(app, app, "03-inventory-count-cold.png")
scr.nb.select(3); app.update(); shot(app, app, "04-inventory-count-house-made-no-par.png")
app.show(OrderScreen); shot(app, app, "05-order-sheet.png")

pdf.order_sheet_pdf(db, os.path.join(out, "order-sheet.pdf"))
pdf.order_sheet_pdf(db, os.path.join(out, "order-sheet-letter.pdf"), size="Letter")
pdf.count_sheet_pdf(db, os.path.join(out, "count-sheet.pdf"))
app.destroy()
