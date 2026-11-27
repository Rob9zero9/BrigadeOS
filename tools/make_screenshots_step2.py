# Step 2 screenshots and sample PDFs. Usage: DISPLAY=:5 python3 tools/make_screenshots_step2.py OUT_DIR
import os, subprocess, sys, tempfile, time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.environ["BRIGADEOS_DB"] = os.path.join(tempfile.mkdtemp(), "demo.db")
subprocess.run([sys.executable, os.path.join(here, "seed_demo.py")], check=True)

from brigadeos import costing, pdf, ui_common  # noqa: E402
from brigadeos.ui import App, InventoryScreen  # noqa: E402
from brigadeos.ui_recipes import DishScreen, RecipeListScreen  # noqa: E402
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
shot(app, app, "01-home-recipe-and-cost-cards-on.png")
db = app.db
wedge = [r for r in db.list_recipes() if r["name"] == "Wedge salad"][0]["id"]
ranch = [r for r in db.list_recipes() if r["name"] == "House ranch"][0]["id"]
app.show(RecipeListScreen, "cost"); shot(app, app, "02-cost-cards-list.png")
app.show(DishScreen, wedge, "cost"); shot(app, app, "03-wedge-salad-cost-card.png")
app.current.switch("recipe"); shot(app, app, "04-wedge-salad-recipe.png")
app.current.system.set("U.S."); app.current.refresh(); shot(app, app, "05-wedge-salad-recipe-us-units.png")
app.current.switch("cost"); shot(app, app, "06-wedge-salad-cost-card-us-units.png")
app.show(DishScreen, ranch, "cost"); shot(app, app, "07-house-ranch-cost-card-5L-15.png")
app.show(InventoryScreen); app.current.nb.select(3); shot(app, app, "08-inventory-house-made-linked.png")

pdf.cost_card_pdf(db, wedge, os.path.join(out, "wedge-salad-cost-card.pdf"))
pdf.recipe_pdf(db, wedge, os.path.join(out, "wedge-salad-recipe.pdf"))
pdf.cost_card_pdf(db, ranch, os.path.join(out, "house-ranch-cost-card.pdf"))
k = costing.scale_factor_by_main(db, wedge, 800, "g")
pdf.recipe_pdf(db, wedge, os.path.join(out, "wedge-salad-recipe-scaled-x4.pdf"), factor=k)
pdf.recipe_pdf(db, wedge, os.path.join(out, "wedge-salad-recipe-letter.pdf"), size="Letter")
app.destroy()
