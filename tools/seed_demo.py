# Makes a throwaway demo database with sample items (for screenshots/testing).
# Usage: BRIGADEOS_DB=/tmp/demo.db python3 tools/seed_demo.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from brigadeos.db import Database

db = Database()
if db.currency() is None:
    db.set_currency("$")
db.set_restaurant_name("Sample Kitchen")
def add(**k): db.add_item(k)
add(area="Dry", description="Tomatoes, whole peeled #10", vendor="Sample Foods", on_hand=1, unit="case", par=4, pack_count=6, pack_size="#10 can", price=31.5, purchase_weight=18, weight_unit="lb", net_weight=109, net_weight_unit="oz", drained_weight=64, drained_weight_unit="oz", yield_pct=100)
add(area="Dry", description="All-purpose flour", vendor="Sample Foods", on_hand=3, unit="each", par=2, pack_count=1, pack_size="25 lb bag", price=14.25, purchase_weight=25, weight_unit="lb", yield_pct=100)
add(area="Dry", description="Basmati rice", vendor="Sample Foods", on_hand=0, unit="each", pack_size="20 lb bag", price=22, purchase_weight=20, weight_unit="lb", yield_pct=100)
add(area="Cold", description="Heavy cream", vendor="Valley Dairy", on_hand=2, unit="qt", par=6, price=4.8, yield_pct=100)
add(area="Cold", description="Onions, yellow", vendor="Green Market", on_hand=10, unit="kg", par=8, pack_count=1, pack_size="50 lb sack", price=3.0, purchase_weight=1, weight_unit="kg", yield_pct=80)
add(area="Freezer", description="Chicken thighs, bone-in", vendor="Sample Foods", on_hand=12, unit="lb", par=20, price=1.9, purchase_weight=1, weight_unit="lb", yield_pct=65)
ranch_item = db.add_item(dict(area="House-Made", description="Ranch dressing", on_hand=2.5, unit="L", cost_per=3.0, cost_basis="L", allergen=True))
add(area="House-Made", description="Spice rub", on_hand=800, unit="g", cost_per=11.2, cost_basis="kg")
add(area="Bar", description="Lime juice", vendor="Valley Dairy", on_hand=4, unit="qt", par=3, price=6.5)
add(area="Chemical", description="Sanitizer concentrate", vendor="Sample Foods", on_hand=1, unit="gal", par=2, price=18)

# ---- step 2 sample: House ranch (5 L for $15.00) and a Wedge salad that uses it ----
buttermilk = db.add_item(dict(area="Cold", description="Buttermilk", vendor="Valley Dairy", on_hand=4, unit="L", par=6, price=4.0, yield_pct=100))
mayo = db.add_item(dict(area="Cold", description="Mayonnaise", vendor="Sample Foods", on_hand=3, unit="L", price=4.0, yield_pct=100))
iceberg = db.add_item(dict(area="Cold", description="Iceberg lettuce", vendor="Green Market", on_hand=1, unit="case", par=2, pack_size="10 kg case", price=33.0, purchase_weight=10, weight_unit="kg", yield_pct=75))
bacon = db.add_item(dict(area="Cold", description="Bacon, sliced", vendor="Sample Foods", on_hand=3, unit="kg", price=6.0, purchase_weight=1, weight_unit="kg", yield_pct=40))
tomato = db.add_item(dict(area="Cold", description="Cherry tomatoes", vendor="Green Market", on_hand=2, unit="kg", price=5.0, purchase_weight=1, weight_unit="kg", yield_pct=100))

ranch = db.add_recipe("House ranch", station="Garde manger", yield_amount=5, yield_unit="L", portions=1, prepared_by="Sample cook")
db.add_costed_line(ranch, buttermilk, 2, "L")
db.add_costed_line(ranch, mayo, 1.75, "L")
db.add_text_line(ranch, "salt and pepper to taste")
db.add_text_line(ranch, "pinch of garlic powder")
db.add_step(ranch, "Whisk buttermilk and mayonnaise in a 22 qt Cambro until smooth.")
db.add_step(ranch, "Season, label, date and chill.", 3, "°C")
db.update_recipe(ranch, notes="Contains milk and eggs.")
item = db.get_item(ranch_item); item["recipe_id"] = ranch; db.update_item(ranch_item, item)

wedge = db.add_recipe("Wedge salad", station="Garde manger", portions=1, serving_size=340, serving_unit="g", prepared_by="Sample cook", menu_price=9)
main = db.add_costed_line(wedge, iceberg, 200, "g")
db.add_costed_line(wedge, bacon, 30, "g")
db.add_costed_line(wedge, tomato, 50, "g")
db.add_costed_line(wedge, ranch_item, 60, "ml")
db.add_text_line(wedge, "salt and pepper to taste")
db.add_text_line(wedge, "pinch of chopped chives")
db.set_main_line(wedge, main)
db.add_step(wedge, "Lay bacon on a parchment-lined sheet pan and bake until crisp. Cool and crumble.", 200, "°C", 15, "minutes")
db.add_step(wedge, "Cut the iceberg into wedges, core left on so it holds together.")
db.add_step(wedge, "Plate the wedge, ladle ranch over the top, then add tomatoes, bacon and chives.")
db.update_recipe(wedge, holding_temp=4, holding_temp_unit="°C", notes="Allergen: house ranch contains milk and eggs. Build to order; hold cut wedges no longer than the shift.")
