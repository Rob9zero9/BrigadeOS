# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""'How to Use BrigadeOS': a plain-language tutorial page that works offline."""
import os
import sys
import tkinter as tk
from tkinter import ttk

from .ui_common import BG, CHARCOAL, LOW_FG, STEEL

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
EXAMPLE_IMAGE = os.path.join(ASSETS, "add-item-green-beans.png")
EDIT_ITEM_IMAGE = os.path.join(ASSETS, "help_edit_item.png")

INTRO = ("BrigadeOS keeps your inventory, your recipes and your costs in one place, on this "
         "computer only. Nothing goes on the internet and nothing is sent anywhere. "
         "The Home menu runs in this order: Inventory, Recipe Manager, Cost Cards, Menu, Catering, "
         "Prime Cost & P&L, Inventory Count, Order Sheet, Nutrition, Recipe Book, Baker's Percentage, "
         "Settings & Backup, How to Use BrigadeOS. "
         "The first time, work through the screens in this order.")

BUG_REPORT = ("If something in BrigadeOS is not working right, you can email a bug report "
              "or send feedback to brigadeos.app@gmail.com. You do not need a GitHub account "
              "to do that. The project home is brigadeos.org.")

SETUP = [
    ("Settings & Backup",
     "Type your restaurant name (it prints at the top of every page). Pick your currency and "
     "your page size, A4 or Letter. Do this first so prices and printouts come out right."),
    ("Inventory",
     "Add everything you buy, one item at a time, in its storage area (Dry, Cold, Freezer, "
     "Bar, Chemical). On Add Item and Edit Item, fill the Bought as row: Purchased Pack "
     "(1 cs), Case Ct (6 cn), Unit Size (2890 g) and the Price for the whole pack, and watch "
     "the live cost line. Type your par. "
     "The bar at the bottom shows this tab's dollar total and All Inventory. Press Recipes ›, "
     "Cost Cards › or Menu › at the top to jump over; Tools ▾ holds Yields, Export SDS "
     "List, Conversion Quick Reference and Daily Pull Sheet. House-Made items (sauces, stocks, dressings) are "
     "made from a recipe, so you add those a little later."),
    ("Recipe Manager",
     "Start a dish. Press Inventory › next to the title to jump back to Inventory and fix a "
     "price, or Menu › to jump to the Menu. Type in the Search box above the list and the "
     "blue highlight jumps to the first match (a name that starts with it comes first); "
     "press Enter, or double-click, to open it. Clear the box and the whole list is still "
     "there. Tables use a very light grey stripe on every other row to make a long line easy "
     "to follow. Add ingredients from your Inventory and type how much of each goes in, then the "
     "method steps with temperature and time. A highlighted Contains: line under Ingredients "
     "lists every allergen in the dish, picked up from each item's Allergens box. Type a "
     "cross-contact note (shared fryer, shared grill) above Step 1 if you need one. "
     "Double-click a step to edit it, or right-click a step to edit, delete, insert a step "
     "above or below, or move it. In the list, Italics = Prep / House-Made: a recipe ticked "
     "Prep / Sub-Recipe, or one that makes a House-Made inventory item, is shown in italics. "
     "The list has tabs like Inventory: Mains, Appetizers, Sides, Sauces, Desserts, Beverages, "
     "Batch / Catering, Prep and Other. On the Recipe page, Section (under Portions) picks "
     "the tab, and Category (under Station) is a drop-down you can also type in (Beef, "
     "Poultry, Soup, Holiday ...). Category shows as a column, and the Search box finds it too. "
     "Click a column heading to sort by it. The narrow # column is only the row's place in "
     "the list; it changes when you sort, change tab or search. A ticked Prep / Sub-Recipe box "
     "puts the recipe on the Prep tab and a ticked Batch / Catering box puts it on the Batch / "
     "Catering tab, whatever its Section is. Untick it and it goes back to its Section's tab. "
     "(They cannot both be ticked; if an older file had both, Prep wins.) Older recipes start "
     "in Other with no Category."),
    ("Cost Cards",
     "The same dish, shown as a cost card. It is one record, so changing an amount on the "
     "recipe changes the cost card too. The back button says ‹ Recipes on both the Cost Card "
     "and the Recipe. Press Inventory › next to the Recipe button to jump to Inventory. "
     "On the Recipe Manager list, press Cost Cards › (next to Inventory ›) to open the Cost "
     "Cards list; on Cost Cards the same button says Recipes ›. "
     "Portions can be worked out automatically (batch yield ÷ serving size) when both are a "
     "weight or both are a volume; type your own count if you want, then press ↺ Reset to "
     "return. Tick Prep / Sub-Recipe (Not Sold Directly) on a batch you do not sell on its "
     "own, or Batch / Catering (Tray / Pan) for a tray or pan you sell as a whole. The two "
     "ticks are mutually exclusive. The card works out the food cost, the cost of one portion "
     "and a suggested menu price. Type your real menu price to see your actual food cost %. "
     "The numbers work out again a moment after you stop typing; you do not have to leave the "
     "box. Serving Size is greyed out on a single-portion plated dish (the dish is the "
     "portion); it opens for a Prep, a Batch, or a dish with more than one portion."),
    ("Menu",
     "Your selling list, in tabs: Mains, Appetizers, Sides, Desserts, Beverages, and "
     "Batch / Catering. Add a menu item: pick the Main Recipe / Item first (a Cost Card or an "
     "inventory item such as bottled beer or canned soda) and the Menu Name fills in from it "
     "(type your own name if you like). Then add Included Sides / Add-ons (a portion of fries, "
     "a dinner roll). Allergens roll up automatically; you can type extras. The live line "
     "shows plate cost, menu price, food cost % and margin, or batch cost, selling price, "
     "cost % and profit on a tray. Press Enter Sales… (or right-click the list) and type a "
     "period name (Dec 2026) "
     "to enter units sold. BrigadeOS then classes each a-la-carte item in that period: "
     "Star, Plowhorse, Puzzle or Dog (the 70% rule, worked out separately in each tab)."),
    ("Inventory Count",
     "Walk the shelves. Click an item, type what is really there, press Enter. It saves and "
     "jumps to the next item. Anything under its par turns red and says LOW."),
    ("Order Sheet",
     "A ready-to-print list of what to order, grouped by vendor. It only lists items that "
     "are below par. Save the PDF and send it to your vendor yourself."),
    ("Backup",
     "In Settings & Backup press Back Up Now. It saves a dated copy of everything, on this "
     "computer or on a USB stick. Do it every week; BrigadeOS reminds you after 7 days. "
     "Restore brings a backup back (your current data is saved first)."),
]

RULES = [
    ("Par is in the item's unit.",
     "If the item's unit is cs (case), a par of 3 means 3 cs. If the unit is lb, a par of 20 "
     "means 20 lb. The unit is shown right next to the Par box."),
    ("The Order Sheet shows only items below par.",
     "An item needs a par, and what is on hand must be LESS than the par. Par 1 with 1 on "
     "hand is not low, so it will not show. Count the shelf on Inventory Count: when on hand "
     "drops under the par, the item appears on the Order Sheet."),
    ("Yield is typed as 80 for 80%.",
     "Yield is how much of what you buy you can actually use. Type 80 for 80%, or 100 when "
     "there is no waste. Do not type 0.8. Inventory > Yields has a starting list to look "
     "up (Trim Yield %). Cooked Yield % (rice, pasta, beans) is NOT an item's Yield %."),
    ("Deleting items does not delete your recipes.",
     "If you clear Inventory to start over, your dishes in Recipe Manager stay put. "
     "BrigadeOS will not let you delete an item that is still used on a dish: take it off "
     "those dishes first, then delete it. To start completely clean, delete the dishes in "
     "Recipe Manager too, or restore a backup from Settings & Backup."),
]

# 0.3.6 to 0.3.14: bar, chemicals, yields, baking, won, units, allergens, Bought as, Cost Card and Menu.
NEW_036 = [
    "Buy by volume: type what the price buys in Purchase Weight or Volume, for example "
    "750 mL for a bottle, 1 gal for a jug of sanitizer, or 15.5 gal for a half keg. "
    "Chemical and Bar items start in L.",
    "Bar cost per pour: on a Bar item, type the pour size (1.5 fl oz, or 16 fl oz for a "
    "beer). Example: a $30.00 bottle of 750 mL is $0.04 a mL; 1.5 fl oz is 44.36 mL; "
    "0.04 × 44.36 = $1.77 a pour, about 16.9 pours.",
    "Bought As (0.3.14): three tiers on Add Item and Edit Item. Purchased Pack is what the "
    "vendor ships (1 cs), Case Ct is what is inside it (6 cn; 1 when it holds just one), "
    "Unit Size is one of those (2890 g), and the Price is for the whole Purchased Pack: "
    "1 cs × 6 cn × 2890 g for $29.50; 1 cs × 24 btl × 355 mL; 1 cs × 12 pk × 12 ea; "
    "4 blk × 160 slc (no Unit Size); 1 cs × 15 dz (eggs: 1 dz = 12 ea); 1 bg × 1 × 3 kg. "
    "The live line under the row works out the total and every useful cost as you type: "
    "per cs, per cn or btl, per kg and g, per lb and oz (or per L and mL, per gal and fl oz), "
    "per dz and ea, and an EP line when Yield % is under 100 or a drained weight is typed. "
    "It never shows a tiny price as $0.00/g. The Order Sheet orders whole packs, always "
    "whole Purchased Packs. On Hand can be counted in the pack (1 bg), the Case Ct unit (btl) or the inner "
    "unit (kg). Yield %, "
    "Label Net Weight and Drained Weight sit in a drawer under that, closed unless the item "
    "already has one of them set. A linked House-Made item shows the live recipe cost in "
    "the locked Cost Per box.",
    "Inventory totals: the bar at the bottom of Inventory shows this tab's on-hand value "
    "and All Inventory, and updates as you go. Press Recipes › (next to the Inventory title) "
    "to jump to Recipe Manager. On Recipe Manager, and on a Cost Card or Recipe, press "
    "Inventory › to jump back. On the Recipe Manager list, Cost Cards › (next to "
    "Inventory ›) opens the Cost Cards list; on Cost Cards the same button says Recipes ›.",
    "Cost Card: the back button says ‹ Recipes on both views. Portions can be worked out "
    "automatically (batch yield ÷ serving size) when both are a weight or both are a volume; "
    "type your own count if you want, then press ↺ Reset to return. Tick Prep / Sub-Recipe "
    "(Not Sold Directly) on a batch you do not sell on its own to highlight Batch Cost and "
    "Cost per Yield Unit and hide the selling price, or Batch / Catering (Tray / Pan) for a "
    "tray you sell as a whole (the two ticks are mutually exclusive). The Amount column "
    "shows 70 g, not a separate quantity and unit.",
    "Menu: Home > Menu. Add a menu item, pick its main Cost Card or an inventory item, and "
    "add Included Sides / Add-ons so the plate cost includes the side. Allergens roll up "
    "from the main item and the sides. Press Enter Sales…, type a period (Dec 2026) and "
    "units sold; each a-la-carte tab then shows Class (Star, Plowhorse, Puzzle or Dog) "
    "using the 70% rule inside that tab only.",
    "Allergens: on any item, type them in the Allergens box under Description, or tick "
    "the U.S. Big 9 from the Big 9 list (Milk, Eggs, Fish, Shellfish, Tree Nuts, Peanuts, "
    "Wheat, Soy, Sesame). Your own words work too, comma-separated. Every recipe and cost "
    "card shows a highlighted Contains: line with all of its ingredients' allergens, "
    "printouts too.",
    "Currency: Settings lists USD, CAD, AUD and NZD (all $, two decimals), KRW, GBP and "
    "EUR. The code shows next to the sign so the dollars are easy to tell apart.",
    "Weight and volume from the label: type the Label Net Weight on any item (a bottle of "
    "beer, a jar of oyster sauce). With a volume too (1 L, label 1,150 g), the item can be "
    "used in g or mL on a recipe: 1,150 g ÷ 1,000 mL = 1.15 g per mL.",
    "Right-click any list (ingredients, method, inventory, dishes, count, order sheet, "
    "yields) for Edit, Delete, and Insert or Move where the order matters. Click anywhere "
    "else, or press Esc, to close it.",
    "SDS: on a Chemical item, paste the web link to its safety data sheet. Inventory > "
    "Tools ▾ > Export SDS List makes one PDF of every chemical and its link, for the SDS "
    "binder. On the Chemical tab, the SDS column says Link when a link is saved and "
    "None Yet when no SDS link is saved.",
    "Daily Pull Sheet: Inventory > Tools ▾ > Daily Pull Sheet. A log of what was pulled "
    "from storage; it never changes Inventory on hand and is separate from the Order Sheet. "
    "Print Sheet makes the 24-line sheet with no prices (your Pre-Filled Lines first). On "
    "paper, T in Station = Transfer (house-made, kept out of food cost) and SM = Staff "
    "Meal. Type each line back in with + Add Line or a double-click. Unit is the item's "
    "unit or cs, so a partial case is fine. Net = Qty Pulled - Qty Returned.",
    "Contacts: Inventory > Tools ▾ > Contacts. One list for vendors, supervisors, staff, "
    "service companies (repair, hood cleaning, pest control) and others. Every contact has a "
    "name, type, company, job title, phone, email and notes. Vendors also have an account number, "
    "order days, delivery days, an order cutoff time and a minimum order; those boxes hide for "
    "the other types. The list is grouped by type, A to Z (vendors by company). Click the Pin "
    "column to pin a go-to contact to the Pinned group at the top. Search looks in every field, Company and Job title included. "
    "Print Phone List (PDF) makes a list for the office wall, without account numbers or notes. "
    "Delete asks first and never changes the vendor names on items or in the Purchase Log. "
    "Contacts stay on this computer and go into every backup.",
    "Yields: Inventory > Tools ▾ > Yields. Change any number, add your own items, Print or "
    "Save PDF.",
    "Conversion Quick Reference: Inventory > Tools ▾ > Conversion Quick Reference. A "
    "look-up sheet only; it never changes recipes, costs or inventory. Pick a tab: Basics "
    "(weight, volume, US measures, temperature, fractions), Baking & Dry Goods, Herbs & "
    "Spices, Fats & Oils, Dairy & Eggs, Starches & Grains (raw to cooked, with the "
    "formulas for how much raw to buy), or Pans & Scoops (hotel pan sizes and capacities, sheet tray cutting yields, and scoop sizes; use the Show buttons to pick one), or Meat Cuts (the IMPS item numbers to give your meat purveyor for Beef, Pork, Lamb and Poultry, with lamb weight ranges A to E in pounds; a dash means that range is not on the chart). Chef's Notes (top right) is one notes pad for your own tips: + New Note puts today's date at the top, Search marks every match, and it saves as you type and goes into every backup. Oz per cup and grams per cup are both shown, and "
    "each row says where its number came from (Gisslen, Book of Yields 8e, the average of "
    "the two, or your own sheet). Type in Search to look across every tab; double-click a "
    "result to see it on its tab. Right-click a row to copy it.",
    "Right-click any typing box (Description, Vendor, SDS, Cross-contact, Notes ...) for Cut, "
    "Copy, Paste, Select All and Insert ° (Add/Edit Step and recipe Notes also have a ° button "
    "at the top right). In a unit list, type a letter to jump to it (c for cs, fl for fl oz). "
    "Numbers can have thousands commas: 2,890 is read as 2890.",
    "Recipe Book (home menu, above Baker's Percentage): a recipe database that is not "
    "costed and not tied to Inventory, for recipes you only want to keep, scale and print. "
    "It has the same tabs (one per Section), Search, # and Category columns as Recipe "
    "Manager, with New Recipe, Open and Delete. Its recipe page looks like the Recipe page "
    "(Station, Portions, Batch Yield, Hold At, Category, Section, Ingredients, Method with "
    "temperature and time, Cross-contact, Notes) but has no Cost Card, Inventory ›, Menu ›, "
    "Prep or Batch tick boxes. Every ingredient is typed: amount, unit and name, so Scale… "
    "and Print / Save PDF… work. Put allergens in Notes. Recipe Book recipes never appear in "
    "Recipe Manager, Cost Cards, Menu or the Order Sheet and are never turned into costed "
    "recipes for you; to cost one, add its ingredients to Inventory and type it again in "
    "Recipe Manager.",
    "Baker's Percentage (home menu): type the weights and the % works out as you type. "
    "Flour is 100%; every other ingredient is its weight ÷ the flour weight × 100.",
    "Korean won: pick ₩ in Settings. Prices show in whole won, like ₩1,395, always "
    "rounded up so a plate is never under-costed. The exact number is kept underneath.",
]

UNITS_HELP = [
    ("One list of units, everywhere.",
     "On Hand, the Bought as pack unit and the size of each use the same list in every "
     "storage area, in short kitchen names. Weight: g, kg, oz, lb. Volume: mL, L, fl oz, qt, "
     "gal, and cL (10 mL). Counts: cs (case), ea (each), dz (dozen, 12 ea), cn (can), btl "
     "(bottle), pk (pack), bg (bag), jar, box, slc (slice), ctn (carton), pail, jug, blk "
     "(block), chb (chub), #10 cn, plus half cs, keg and half keg. Older files with the long "
     "names (case, each, bottle ...) are switched over by themselves when they open. Recipe "
     "lines also have tsp, tbsp, cup and pt. "
     "With Show units on U.S., a recipe's volume lines (and scaled lines, on screen and in "
     "the PDFs) read in kitchen measures: tsp, tbsp, cup, qt, gal. 12 tsp shows 4 tbsp, 48 "
     "tsp shows 1 cup, and 3 tsp x 4 shows 4 tbsp. Metric keeps mL and L, weight is "
     "unchanged, and Inventory, prices and the Total line under Bought As still use fl oz and "
     "gal. Only the display changes; the amount you typed is kept, and Edit shows it exactly. "
     "Recipe lines are rounded the way a cook measures: tsp in eighths, tbsp and cup in "
     "quarters and thirds (0.507 cup shows 1/2 cup, 6.34 cup shows 6 1/3 cup), oz to 1/4 "
     "from 1 oz up, lb, qt and gal to 1/4. In Metric, g is whole from 10 g and one decimal "
     "below 10 g, mL is whole, and kg and L have up to 2 decimals. "
     "If you pick a unit that cannot be costed (cups of flour, or ea without a pack or "
     "label weight), you can still choose it; a plain message explains what is needed."),
    ("Weight and volume do not mix.",
     "BrigadeOS never guesses how heavy a cup of something is. An item you count in kg can go "
     "in a recipe as g, kg, oz or lb. With a Label Net Weight AND a volume (1 L bottle, label "
     "1,150 g) it can go in as g or mL. A counted item with a label weight can be used by the "
     "can or by weight."),
    ("Prices have the currency in front and two decimals.",
     "Type just the number, like 45 or 45.50, with no currency sign. The sign you chose in "
     "Settings is shown beside the box."),
    ("Type to find an item.",
     "In Add Ingredient, and when you link a House-Made item to a recipe, type the start of "
     "a name — t or T for tomato. It is not case-sensitive. Items that start with what you "
     "typed come first, then names that contain those letters. Type more letters to narrow "
     "the list (tom). Esc clears the search. Down and Enter pick from the list."),
]

KEYS_HELP = [
    ("Up and Down move between boxes.",
     "In a form or popup (Add Item, Add Ingredient, Scale, Settings, and the others), "
     "Up and Down move to the previous or next box, the same way Tab and Shift+Tab do. "
     "They do not change a closed drop-down, so a unit cannot jump by accident. "
     "To open a drop-down, click it, or press Alt+Down or F4. Then Up, Down and Enter pick. "
     "In a list, Up and Down still move the row. On Inventory Count, they walk the shelf "
     "list even while you are typing in the On hand box. In a type-to-search box, Down "
     "opens the list. In a multi-line notes or method box, Up and Down still move between "
     "lines. Enter saves a popup (except in a multi-line box, where it starts a new line) "
     "and Escape closes it."),
]

# 0.3.17: the Catering page (its own part of the How-To page, after House-Made items)
CATERING_INTRO = ("Cost an event and print the customer quote and a packing checklist. Event tab: "
     "customer, event name, date, address, final count due, dietary notes, bar times, service "
     "style (buffet, plated or reception), the client's budget and the deposit paid. Cost Card "
     "tab: type the Headcount, the event Q-factor %, your target Food cost %, a Prep buffer % "
     "and the step the price rounds UP to ($0.50, or 1000 for won). Add a line for each dish: "
     "a recipe (its Food Total ÷ portions, before Q, so Q is added once for the whole event), "
     "an inventory item (a bought cake or a can of soda), or a manual line with a typed cost. "
     "Each line is Per guest (decimals allowed, 1.5 lemonade) or a Fixed quantity (2 sheet "
     "cakes), and Included in the price per person or Charged separately (a suggested price "
     "you can type over; 0 prints as Complimentary, and separate items are billed on "
     "consumption, not in the quote total). Charges (Labor, Delivery / fuel, Rentals, or your "
     "own) are a flat amount or a % of the subtotal, with an optional markup % on one line. "
     "The prep buffer only changes how much to make. Open… lists saved events and templates; "
     "everything saves as you type. Checklist tab: your own lists (Drop-off, Full Service, "
     "Bar) with section headings, printed two lists side by side with Packed, Loaded and "
     "Returned boxes. Client Menu tab: standing takeaway menu sheets with editable menu "
     "headings, longer printed dish descriptions, per-serving macros from recipes "
     "(incomplete dishes print with blank macros on the client PDF), and Price per person "
     "typed in or filled from a saved catering template.")


SCALE_INTRO = ("Open a dish and press Scale…. Pick the main item (the ingredient you size the "
               "batch on), type how much of it you want now, and pick its unit. The new amount "
               "can be in any unit of the same kind as the main item, in the U.S. system or "
               "metric, so a main item of 2 lb can be scaled to 5 kg. On the Cost Card, the Set Main "
               "Item button stars the selected ingredient so Scale… opens with it picked; "
               "click it again on the starred ingredient to clear the star.")
SCALE_STEPS = [
    "Example: fried chicken has 2 lb of chicken thigh. You want to cook 5 kg. "
    "5 kg = 11.02 lb, so the scale factor is 11.02 ÷ 2 = 5.51.",
    "Every ingredient is multiplied by that factor and stays in its own unit: 2 cup of oil "
    "becomes 11.02 cup, 3 ea of eggs becomes 16.5 ea (counted items scale by the factor "
    "too). Amounts are rounded the way a cook reads them.",
    "An uncosted line that has an amount (like 750 mL water) scales too. A line with no amount, "
    "like salt and pepper to taste, stays as written.",
    "Save PDF prints a scaled recipe or cost card for the binder. The base recipe is never "
    "changed.",
    "Batch yield is worked out automatically as the sum of the ingredient amounts (weight "
    "with weight, volume with volume, including uncosted lines such as water). You can type a "
    "different number, for example after baking loss, and press Back to Automatic to return.",
    "A weight cannot be scaled to a volume (5 kg of chicken to 3 cups): BrigadeOS does not "
    "know the density, so it asks you to pick the same kind of unit. The one exception is an "
    "item with a Label Net Weight and a volume (1 L bottle, label 1,150 g): that one can go "
    "either way.",
]

PORTION_INTRO = ("Recipe Manager > Portion Calculator… answers: I have this many guests, how "
                 "much do I make? It opens with the recipe you highlighted. Type the guests and "
                 "pick how you portion it. Nothing is saved and the recipe never changes.")
PORTION_STEPS = [
    "Each: 1 guest = 1 piece (cordon bleu, burgers). Batches = guests ÷ the portions one "
    "batch makes.",
    "Pan cuts: pick the pan and the cuts per pan (full 24, half 12, third 8 to start; these "
    "are not from the book, change them to match how you cut; any other pan, type the cuts). "
    "Pans = guests ÷ cuts, rounded up. Type how much one piece weighs and it works out the "
    "batches from the batch yield.",
    "Scoop or weight: type the weight of one served portion and the net food weight in one "
    "pan (filled pan minus the empty pan). Portions per pan are rounded down, pans rounded "
    "up. It shows the pan's nonspill quarts from the Book of Yields so you can check by eye "
    "that the food fits.",
    "Food cost comes from the recipe's Cost Card, so it changes when AP prices change. Show "
    "Me the Math walks through every step. Save PDF… and Print make the same scaled recipe "
    "as Scale…, with the plan and the date on top.",
]

# Prime Cost & P&L (its own part of the How-To page, after Catering)
PL_INTRO = ("Open Prime Cost & P&L on the Home menu to see how the kitchen is doing for a "
            "week or a month. The page reads top to bottom like a P&L: Sales, Cost of Sales, "
            "Gross Profit, Labor, then a highlighted PRIME COST line (cost of sales + labor), "
            "then the other expenses down to Net Profit. Each line shows $ and % of sales. "
            "Switch between Week, Month, Quarter and Year with < Prev and Next >. Week food "
            "cost comes from the Daily Pull Sheet (Transfer and Staff Meal lines left out) "
            "plus direct food purchases. Month food cost is beginning inventory + food "
            "purchases - ending inventory - staff and comp meals.")
PL_STEPS = [
    "Enter Sales & Purchases…: the Daily Sales tab is a Sun-Sat grid for Food Sales and "
    "Beverage Sales. The Invoices & Purchases tab is the Purchase Log: type each vendor "
    "invoice or receipt as it comes in (Date, Vendor / Source, Type, Amount, and an "
    "optional Invoice # / Note), show This Week or This Month, and edit or remove a row.",
    "Labor & Schedule…: the Employees list and the Sun-Sat weekly schedule. Type shifts "
    "like 8-4 or 8a-4p. It shows hours only, never wages. Repeat Week copies last week's "
    "shifts, and Print Schedule PDF prints it sideways.",
    "Pay Rates… opens from inside the Labor section: hourly wages, salaries, and Payroll "
    "Taxes & Benefits %, with a plain Show the math breakdown.",
    "Targets & FY…: set the yellow and red target % for Food Cost, Beverage Cost, Labor "
    "and Prime Cost, and the month your fiscal year starts.",
    "Save PDF and Export Excel… make the statement for the binder or the owner. The PDF "
    "shows labor totals only, with no individual pay rates.",
]

NUTRITION_INTRO = ("Open Nutrition on the Home menu to link your inventory items so "
                   "Recipe pages, Cost Cards and Recipe PDFs show per-portion calories, protein, "
                   "fat, carbs and sodium. Blank is not zero. Every item gets its numbers in one "
                   "of three ways:")

NUTRITION_STEPS = [
    ("1. Match a USDA food (optional add-on). Pick a purchased item and click Search USDA… "
     "to pull its numbers from the offline USDA SR Legacy list."),
    ("2. House-Made items with a prep recipe. They calculate automatically from their prep "
     "recipe's ingredients and finished batch weight. If an ingredient inside the prep recipe "
     "is missing its link, BrigadeOS shows the numbers it can calculate with an *."),
    ("3. Enter from Label…. For store brands, specialty spices or items not in USDA, click "
     "Enter from Label… and copy the serving size and the five numbers (Calories, Total Fat, "
     "Sodium, Total Carbohydrate, Protein). If the label says \"1 package,\" type the net "
     "weight from the front of the package."),
]

HOUSE_INTRO = ("A dish you make in-house, such as a loaf of ciabatta, can become a "
               "House-Made item so other dishes can use it at its real cost.")
HOUSE_STEPS = [
    "Open the bread's Cost Card or Recipe and press Make House-Made Item. The loaf appears "
    "under the House-Made tab in Inventory, costed from the recipe: food total ÷ batch yield.",
    "In a sandwich recipe, add that House-Made bread as an ingredient (for example 80 g of "
    "the ciabatta). The sandwich's cost card then uses the real cost of the loaf, not a "
    "guessed purchased price.",
    "If the bread is already a House-Made item, the button tells you so rather than making a "
    "second one. The batch yield needs to be a weight or a volume so the cost per kg or per L "
    "can be worked out; the automatic yield is enough.",
]


EDIT_ITEM_INTRO = ("Open Inventory, pick a storage tab, and press Add Item or double-click a "
                   "row to Edit Item. The top of the box is always in view: Description, "
                   "Storage Area, Allergens right under Description (tick the Big 9 or type "
                   "your own, comma-separated), Vendor, On Hand and Par. Par uses the same "
                   "unit as On Hand.")

EDIT_ITEM_STEPS = [
    "Bought As has three tiers: Purchased Pack × Case Ct × Unit Size for $Price. Type "
    "1 cs × 6 cn × 2890 g for $29.50, 12 btl × 1 × 250 mL for $36.00, or 1 bg × 1 × 3 kg "
    "for a single bag. The Price is for "
    "the whole Purchased Pack. Case Ct starts at 1. Leave Unit Size blank when the Case Ct "
    "is already the smallest thing you use: 4 blk × 160 slc, 1 cs × 15 dz.",
    "In the Purchased Pack unit box, type a letter to jump to a unit, or type your own "
    "pack size that isn't on the list, like 750 mL bottle. That box looks lighter than "
    "the other unit boxes because you can type in it.",
    "The live line under that row updates as you type, for example Total: 8,520 mL · "
    "$35.00/cs · $1.46/btl · $4.11/L ($0.0041/mL) · $15.55/gal ($0.1215/fl oz). With a "
    "drained weight (typed for ONE can) or a Yield % under 100 an EP line follows: a #10 cn "
    "of 2,840 g that drains to 1,750 g for $7.00 is $7.00 ÷ 1,750 g = $4.00/kg.",
    "The Order Sheet orders whole packs (whole Purchased Packs). There is no tick box for "
    "it: a case is "
    "always a whole case. On Hand can be counted in the pack, the Case Ct unit or the inner "
    "unit (1 bg of 3 kg, 1 btl of 1 L, 12 pk of 12 ea); Cost Cards still cost by the inner "
    "unit. #10 cn is in every unit list.",
    "Yield %, Label Net Weight and Drained Weight sit in a drawer under the live line. Press "
    "+ Yield %, Label Net Weight & Drained Weight to open it. It starts closed, and opens on "
    "its own when an item already has a yield other than 100%, a label net weight, or a "
    "drained weight.",
    "A House-Made item linked to a recipe shows the live cost in the locked Cost Per box, "
    "for example $6.80 / kg (from recipe), instead of an empty box.",
    "The bar at the bottom of Inventory shows this tab's on-hand dollar total and All "
    "Inventory, and updates when you add, edit or delete items or switch tabs.",
    "On Inventory, press Recipes ›, Cost Cards › or Menu › to jump over; Tools ▾ (after "
    "Menu ›) holds Yields, Export SDS List, Conversion Quick Reference, Daily Pull Sheet and Contacts. On Recipe Manager, and on a Cost Card or Recipe, press Inventory › or "
    "Menu › to jump over. The Menu has Inventory ›, Recipes › and Cost Cards ›. The back "
    "button on a dish says ‹ Recipes on both views.",
    "Menu Price stays in step with the Cost Card: a Menu item made from a recipe, with no "
    "included sides, shares the recipe's Menu Price, so editing either one changes the "
    "other. A Menu item with included sides keeps its own Menu Price; Edit Menu Item says "
    "so under the price.",
    "On the Cost Card, portions can be worked out automatically (batch yield ÷ serving size) "
    "when both are a weight or both are a volume. Type your own count if you want, then press "
    "↺ Reset to return. Tick Prep / Sub-Recipe (Not Sold Directly) on a batch you do not sell "
    "on its own.",
]

EXAMPLE_INTRO = ("Worked example: a case of green beans. In Inventory, open the Dry tab, click "
                 "Add Item and fill the box in like this:")

# (field, what to type, why) in the order the Add Item box shows them
FIELD_NOTES = [
    ("Description", "Green beans", "The name you will pick in a recipe."),
    ("Storage area", "Dry", "Where it lives. Canned goods are Dry."),
    ("Allergens", "(blank)", "None of the Big 9 here. A sauce might be Milk, Wheat."),
    ("Vendor", "Custom Foods", "Who you buy it from. The Order Sheet groups by vendor."),
    ("On hand", "1  cs", "What is on the shelf right now. Par uses this same unit."),
    ("Par", "3", "How many cases you want on the shelf."),
    ("Bought as", "1 cs  ×  6 cn  ×  (blank)  for  45.00",
     "Purchased Pack, Case Ct, Unit Size (if you know it) and the price of the whole pack. "
     "A case of 6 cans at $45.00 is 1 cs × 6 cn for $45.00. A bottle is 1 btl × 1 × 250 mL."),
    ("Yield %", "100", "Inside the drawer. Type 80 for 80%. 100 means nothing is thrown away."),
    ("Label net weight", "3  lb", "Inside the drawer. The weight on the label of one can."),
    ("Drained weight", "2  lb", "Inside the drawer. What is left of ONE can after draining. "
                                "Costing by weight uses this one (that is your EP)."),
]

EXAMPLE_MATH = [
    "Cost of one can: $45.00 ÷ 6 cans = $7.50 a can.",
    "Cost by the pound: the drained weight is 2 lb a can, so $7.50 ÷ 2 lb = $3.75 per lb. "
    "(If you leave the drained weight blank, the net weight is used instead.)",
    "In a recipe, Add Ingredient > Green beans offers g, kg, oz, lb, ea, dz, cs and cn.",
    "Order: par 3 cs − 1 on hand = 2. The Order Sheet shows Green beans, Custom Foods, "
    "2 cs.",
]


class HowToScreen(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG, padx=20, pady=14)
        self.app = app
        f = app.family
        from .ui import HomeScreen
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x")
        ttk.Button(top, text="‹ Home", command=lambda: app.show(HomeScreen)).pack(side="left")
        tk.Label(top, text="How to Use BrigadeOS", font=(f, 20, "bold"), fg=CHARCOAL,
                 bg=BG).pack(side="left", padx=16)

        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill="both", expand=True, pady=(10, 0))
        self.canvas = tk.Canvas(wrap, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.page = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.page, anchor="nw")
        self.page.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self.on_resize)
        self.bind_wheel()
        self.image = None
        self.edit_item_image = None
        self.edit_item_text = None
        self.build(f)

    # ---- scrolling ------------------------------------------------------
    def bind_wheel(self):
        def wheel(e):
            if sys.platform == "darwin":
                self.canvas.yview_scroll(-1 * e.delta, "units")
            elif e.num == 4:
                self.canvas.yview_scroll(-3, "units")
            elif e.num == 5:
                self.canvas.yview_scroll(3, "units")
            else:
                self.canvas.yview_scroll(-1 * (e.delta // 120), "units")
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind_all(seq, wheel)
        self.bind("<Destroy>", lambda e: [self.unbind_all(s) for s in
                                          ("<MouseWheel>", "<Button-4>", "<Button-5>")]
                  if e.widget is self else None)

    def on_resize(self, event):
        self.canvas.itemconfigure(self.win, width=event.width)
        for lab in self.wrapped:
            lab.config(wraplength=max(event.width - 60, 300))

    def _embed_edit_item_picture(self, parent):
        """Show the Edit Item screenshot in a Text widget, just under the walkthrough."""
        holder = tk.Frame(parent, bg="#FFFFFF", highlightthickness=1,
                          highlightbackground="#D5D9DD")
        holder.pack(anchor="w", pady=(6, 10), padx=(8, 0))
        text = tk.Text(holder, wrap="none", bd=0, highlightthickness=0, bg="#FFFFFF",
                       cursor="arrow", padx=6, pady=6, relief="flat")
        self.edit_item_text = text
        try:
            img = tk.PhotoImage(master=self, file=EDIT_ITEM_IMAGE)
        except tk.TclError:
            text.insert("1.0", "(Edit Item picture missing)")
            text.config(state="disabled", width=40, height=2)
            text.pack()
            return
        # Keep references on the screen AND on the Text widget so garbage collection
        # cannot drop the image (Tk would then show a blank box).
        self.edit_item_image = img
        text.image = img
        text.image_create("1.0", image=img)
        text.config(state="disabled")
        pad = 12
        holder.configure(width=img.width() + pad + 2, height=img.height() + pad + 2)
        holder.pack_propagate(False)
        text.place(x=0, y=0, width=img.width() + pad, height=img.height() + pad)

    # ---- content --------------------------------------------------------
    def build(self, f):
        self.wrapped = []
        p = self.page

        def heading(text):
            tk.Label(p, text=text, bg=BG, fg=CHARCOAL, font=(f, 15, "bold")).pack(
                anchor="w", pady=(18, 6))

        def para(text, bold=False, fg=CHARCOAL, parent=None, indent=0):
            lab = tk.Label(parent or p, text=text, bg=BG, fg=fg, justify="left", anchor="w",
                           font=(f, 11, "bold" if bold else "normal"), wraplength=860)
            lab.pack(anchor="w", padx=(indent, 0), pady=(0, 4))
            self.wrapped.append(lab)
            return lab

        para(INTRO)
        heading("Found a bug?")
        para(BUG_REPORT)
        heading("Set it up in this order")
        for n, (name, text) in enumerate(SETUP, 1):
            box = tk.Frame(p, bg="#FFFFFF", highlightthickness=1, highlightbackground="#D5D9DD",
                           padx=12, pady=8)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=f"{n}.  {name}", bg="#FFFFFF", fg=CHARCOAL,
                     font=(f, 12, "bold")).pack(anchor="w")
            lab = tk.Label(box, text=text, bg="#FFFFFF", fg=CHARCOAL, justify="left",
                           anchor="w", font=(f, 11), wraplength=840)
            lab.pack(anchor="w")
            self.wrapped.append(lab)

        heading("Inventory and the Edit Item box")
        para(EDIT_ITEM_INTRO)
        for line in EDIT_ITEM_STEPS:
            para("•  " + line, indent=8)
        self._embed_edit_item_picture(p)

        heading("Three things that trip people up")
        for title, text in RULES:
            box = tk.Frame(p, bg="#FFF6E5", highlightthickness=1, highlightbackground="#E8CFA0",
                           padx=12, pady=8)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=title, bg="#FFF6E5", fg="#6B4A00", font=(f, 12, "bold")).pack(
                anchor="w")
            lab = tk.Label(box, text=text, bg="#FFF6E5", fg=CHARCOAL, justify="left",
                           anchor="w", font=(f, 11), wraplength=840)
            lab.pack(anchor="w")
            self.wrapped.append(lab)

        heading("Units")
        for title, text in UNITS_HELP:
            box = tk.Frame(p, bg="#FFFFFF", highlightthickness=1, highlightbackground="#D5D9DD",
                           padx=12, pady=8)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=title, bg="#FFFFFF", fg=CHARCOAL, font=(f, 12, "bold")).pack(
                anchor="w")
            lab = tk.Label(box, text=text, bg="#FFFFFF", fg=CHARCOAL, justify="left",
                           anchor="w", font=(f, 11), wraplength=840)
            lab.pack(anchor="w")
            self.wrapped.append(lab)

        heading("Moving around")
        for title, text in KEYS_HELP:
            box = tk.Frame(p, bg="#FFFFFF", highlightthickness=1, highlightbackground="#D5D9DD",
                           padx=12, pady=8)
            box.pack(fill="x", pady=3)
            tk.Label(box, text=title, bg="#FFFFFF", fg=CHARCOAL, font=(f, 12, "bold")).pack(
                anchor="w")
            lab = tk.Label(box, text=text, bg="#FFFFFF", fg=CHARCOAL, justify="left",
                           anchor="w", font=(f, 11), wraplength=840)
            lab.pack(anchor="w")
            self.wrapped.append(lab)

        heading("Scaling a recipe up or down")
        para(SCALE_INTRO)
        for line in SCALE_STEPS:
            para("•  " + line, indent=8)

        heading("Copy as New Dish: start a variant from a recipe you already have")
        para("On the Recipe Manager list, highlight a recipe and press Copy as New Dish (between "
             "Delete and Portion Calculator). Type the new name, or keep the one offered, "
             "which is the recipe's name with (copy) added, and press Copy. The copy gets the "
             "same ingredients, method steps, portions and settings, and its own Cost Card. "
             "The original recipe stays as it is. The copy opens right away, so you can change "
             "it into the new dish. A name that is already used is not allowed; pick another "
             "one. The House-Made link, Menu items and catering lines stay with the original.")

        heading("Portion Calculator: how much to make for your guests")
        para(PORTION_INTRO)
        for line in PORTION_STEPS:
            para("•  " + line, indent=8)

        heading("Bar, chemicals, yields, baking, units, allergens and currency")
        for line in NEW_036:
            para("•  " + line, indent=8)

        heading("House-Made items, such as bread in a sandwich")
        para(HOUSE_INTRO)
        for line in HOUSE_STEPS:
            para("•  " + line, indent=8)

        heading("Catering: event costing, quote and packing checklist")
        para(CATERING_INTRO)

        heading("Prime Cost & P&L: weekly and monthly P&L, labor and prime cost")
        para(PL_INTRO)
        for line in PL_STEPS:
            para("•  " + line, indent=8)

        heading("Nutrition: three ways an item gets its numbers")
        para(NUTRITION_INTRO)
        for line in NUTRITION_STEPS:
            para("•  " + line, indent=8)

        heading("Example: green beans, from the shelf to the Order Sheet")
        para(EXAMPLE_INTRO)
        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", pady=(4, 0))
        try:
            self.image = tk.PhotoImage(master=self, file=EXAMPLE_IMAGE)
            tk.Label(row, image=self.image, bg=BG, bd=1, relief="solid").pack(side="left",
                                                                           anchor="n")
        except tk.TclError:
            tk.Label(row, text="(example picture missing)", bg=BG, fg=LOW_FG).pack(
                side="left", anchor="n")
        notes = tk.Frame(row, bg=BG)
        notes.pack(side="left", anchor="n", padx=(16, 0), fill="x", expand=True)
        for field, typed, why in FIELD_NOTES:
            tk.Label(notes, text=f"{field}:  {typed}", bg=BG, fg=CHARCOAL, anchor="w",
                     font=(f, 10, "bold")).pack(anchor="w")
            lab = tk.Label(notes, text=why, bg=BG, fg=STEEL, justify="left", anchor="w",
                           font=(f, 10), wraplength=250)
            lab.pack(anchor="w", pady=(0, 3))
        tk.Label(p, text="What BrigadeOS works out from that", bg=BG, fg=CHARCOAL,
                 font=(f, 12, "bold")).pack(anchor="w", pady=(14, 4))
        for line in EXAMPLE_MATH:
            para("•  " + line, indent=8)
        tk.Label(p, text="", bg=BG).pack(pady=10)
