# BrigadeOS 0.3.30-beta

A free, offline desktop app for working chefs: inventory, recipes, cost cards,
counts, order sheets, and backups. Licensed under the GNU General Public License
v3.0 or later (see `LICENSE`). Nothing is sent anywhere: no cloud, no network.

This is the current beta, 0.3.30-beta (see `CHANGELOG.md` for what changed). The plan it follows is
`docs/BrigadeOS_Spec_v0.3.docx`. Open **How to Use BrigadeOS** on the home menu for a short
walk-through with a worked example.

## Getting started on Windows, Mac, Linux

You do not need to be a programmer. The short version is below; `INSTALL.md` has
the same steps with a little more detail.

**1. Unzip** `BrigadeOS-0.3.30-beta.zip` and open the new folder. Leave that
folder where you can find it; the app runs from it.

**2. Start the app** with the file for your computer.

### Windows

1. If Python is not already installed, get it from
   [https://www.python.org/downloads/](https://www.python.org/downloads/).
   On the first installer screen, tick **Add python.exe to PATH**. Leave the
   **tcl/tk** option ticked (it is included by default).
2. Double-click `run_brigadeos.bat`.
3. If Python is missing, a short message explains what to do, with the
   python.org link and a reminder to tick **Add python.exe to PATH**. Follow
   that, then double-click the file again.

A console window may flash and close; the BrigadeOS window then opens on its
own. On Windows 11, the taskbar shows the BrigadeOS toque icon.

**Desktop shortcut (0.3.22).** Double-click `create_windows_shortcut.bat` once. It puts a
BrigadeOS shortcut with the toque icon on your Desktop. If you move the BrigadeOS folder,
double-click it again.

### Mac

1. If Python is not already installed, get it from
   [https://www.python.org/downloads/](https://www.python.org/downloads/).
2. Double-click `run_brigadeos.command`. The first time, macOS may ask; choose
   **Open**. If it blocks the file, right-click it, choose **Open**, then confirm.
3. If Python is missing, a short message explains how to install it.

### Linux (Ubuntu and others)

Ubuntu already has Python. BrigadeOS also needs the toolkit that draws its
windows. In Terminal, once:

    sudo apt update
    sudo apt install python3-tk

(On Fedora: `sudo dnf install python3-tkinter`.) Then double-click
`run_brigadeos.sh` (choose **Run** or **Run as a Program** if asked), or in
the folder type `./run_brigadeos.sh`.

To add BrigadeOS to the applications menu, run `./install-launcher.sh` from
the unzipped folder. Leave that folder where it is; if you move it, run the
command again. You can also double-click `BrigadeOS.desktop`. The first time,
Ubuntu 24.04 may require you to right-click it and choose **Allow Launching**.

### The first time

The app asks for your currency: USD, CAD, AUD or NZD (all $), KRW (₩), GBP (£)
or EUR (€). You can change it later in
Settings, but prices you already typed are **not** converted, so you would
have to re-enter them. A restaurant or kitchen name is optional; you can add
or change it later in Settings.

## Your data

Everything saves automatically to one file in a BrigadeOS folder in your home
folder:

- Windows: `C:\Users\<you>\BrigadeOS\brigadeos.db`
- Mac: `/Users/<you>/BrigadeOS/brigadeos.db`
- Linux: `/home/<you>/BrigadeOS/brigadeos.db`

Copy that file and you copy your kitchen. Backups and restore points are
handled in **Settings & Backup**. To use a different file, set the
`BRIGADEOS_DB` environment variable to its path.

## What it does

**Home menu.** Inventory, Recipe Manager, Cost Cards, Menu, Catering, Prime Cost &
P&L, Inventory Count, Order Sheet, Nutrition, Recipe Book, Baker's Percentage,
Settings & Backup, How to Use BrigadeOS.

**Prime Cost & P&L.** Open it from the Home menu. It lays out the P&L the way a
kitchen reads it: Sales, Cost of Sales, Gross Profit, Labor, and a highlighted
**PRIME COST** (cost of sales + labor), then the other expenses down to Net Profit,
each with $ and % of sales. Switch between **Week**, **Month**, **Quarter** and
**Year**. Week food cost comes from the Daily Pull Sheet plus direct food purchases;
month food cost is beginning inventory + food purchases − ending inventory − staff
and comp meals. **Labor & Schedule...** keeps the employees and the Sun–Sat weekly
schedule (hours only, no wages on screen or print). **Pay Rates...** holds the wages.
**Save PDF** and **Export Excel...** make the statement for the binder.

**Purchase Log.** Inside Prime Cost & P&L, press **Enter Sales & Purchases...** and
open the **Invoices & Purchases** tab. Log each vendor invoice or receipt as it comes
in: Date, Vendor / Source, Type (Food - Direct, Food - Storeroom or Beverage),
Amount, and an optional Invoice # / Note. Show **This Week** or **This Month**, and
edit or remove a row. The totals feed the P&L food and beverage cost.

**Recipe tabs, Category and Section.** Recipe Manager and Cost Cards have tabs like
Inventory: Mains, Appetizers, Sides, Sauces, Desserts, Beverages, Batch / Catering, Prep
and Other. On a recipe's page, **Section** picks the tab and **Category** (Beef, Chicken,
Soup, Holiday ... or your own word) is shown as a column; Search finds both, across all
tabs. A ticked Prep / Sub-Recipe box puts the recipe on the Prep tab and a ticked
Batch / Catering box on the Batch / Catering tab; unticked, it goes back to its Section's
tab. Click a heading to sort. The narrow **#** column on Recipe Manager, Cost Cards,
Recipe Book, Inventory and Menu is only the row's place in the list.

**Recipe Book.** A recipe database that is not costed and not linked to Inventory (home
menu, above Baker's Percentage): the same tabs, Search, # and Category, and a recipe page
like the Recipe view with typed ingredients (amount, unit, name). Scale…, Print and
Save PDF… work. Its recipes stay out of Recipe Manager, Cost Cards, Menu and the Order Sheet.

**Catering (0.3.17).** One page with four tabs. **Event**: customer, event name, date,
address, final count due, dietary notes, bar times, service style (buffet, plated,
reception), client budget, deposit paid, an over/under range and a Client provides / Notes
box. **Cost Card**: headcount, event Q%, target food cost %, prep buffer % and the round-up
step ($0.50 by default, 1000 for won). Lines are recipes (cost per portion before Q, so Q is
added once), inventory items or typed manual lines; per guest or a fixed quantity; Included
in the price per person or Charged separately (suggested price, 0 = Complimentary, billed on
consumption). Charges are a flat amount or a % of the subtotal, with an optional markup on
one line. The prep buffer changes only how much to make. **Quote PDF…** lists every item
with one price per person; costs, Q and food cost % never print. **Checklist**: saved
packing lists with your own section headings, printed two lists side by side with Packed,
Loaded and Returned boxes, Packed by / Checked by lines and a Notes space. Events save as
you type and can be saved as templates. **Client Menu (0.3.27)**: standing takeaway menu sheets for clients shopping around, with editable menu headings, longer printed dish descriptions (without changing recipes or the Cost Card), smaller per-serving macros from Inventory nutrition links (incomplete dishes print with blank macros on the client PDF), and Price per person typed in or filled from a saved catering template.
A **Go to ▾** menu at the top (0.3.18) jumps to Recipe Manager, Cost Cards or Inventory;
the event is saved first. On the Event tab, Client budget and Deposit paid show a $
(or your currency sign), and a short gray hint under Final count due says it is the last
day to give the final guest count.

**Daily Pull Sheet (0.3.21).** Inventory > **Tools ▾** > Daily Pull Sheet... A daily
record of what was pulled from storage. It is a log only: it never changes Inventory on
hand, and it is separate from the Order Sheet. Storeroom items only; directs (produce,
dairy, eggs, fresh fish) stay off. **Print Sheet** or **Save PDF…** makes the 24-line
sheet with no prices: the chef's high-cost items first (pick them with **Pre-Filled
Lines...**), then empty lines to write in, with Date, Shift (AM / PM), Pulled by and
Checked by. On paper, write T in Station for a house-made transfer and SM for a staff
meal. Then type each line back in (**+ Add Line**, or double-click a line): Shift,
Station, Location, Item, Unit (the item's unit or cs, so a partial case is fine), Qty
Pulled, Qty Returned and Initials, with Transfer (house-made, kept out of food cost so
nothing counts twice) and Staff Meal ticks. Net = Qty Pulled - Qty Returned shows in the
app only. **‹ Prev Day** and **Next Day ›** go through the days; Shift picks All, AM or PM.
A note shows the planned P&L check (not built yet): expected ending = beginning +
purchases - net pulls, variance = actual count - expected; each kitchen sets its own
target, and it never replaces the count. The pulls go into every backup.

**Copy as New Dish (0.3.20).** Recipe Manager > **Copy as New Dish** (between Delete and
Portion Calculator). Highlight a recipe, press it, and type a new name (it starts as
"<name> (copy)"). The copy gets the ingredients, method, portions and settings, and its own
Cost Card; the original stays as it is. The copy opens right away so you can change it into
the variant. A name already used is refused.

**Portion Calculator (0.3.19).** Recipe Manager > **Portion Calculator…**. Type the
guests, pick the recipe and how you portion it (Each, Pan cuts, or Scoop or weight), and it
tells you how many pans and batches to make, with the food cost from the Cost Card and a
plain "Show Me the Math". Save PDF… and Print make the scaled recipe with the plan on top.
Nothing is saved and the recipe never changes.

**Contacts (0.3.31).** Inventory > **Tools ▾** > Contacts... One list for everybody the
kitchen calls: vendors, supervisors, staff, service companies (repair, hood cleaning, pest
control) and others. **Add** a contact with its name, type, company, job title, phone, email
and notes. Staff covers both front of house and back of house. Vendors also get an account number, order days, delivery days, an order cutoff
time and a minimum order; those boxes hide for the other types. The list is grouped by
type and sorted A to Z inside each group; vendors are sorted by company, then by name. Every row has the same columns: Pin, Name, Company,
Job title and Phone. A vendor with no rep name shows the company under Name. Click the **Pin** column (or **Pin to Top** in the details panel) to
put a go-to contact in the **Pinned** group at the top; a pinned contact shows only there.
**Search** looks in every field. Click a contact to see its details on the right.
**Delete** asks first; deleting a vendor contact never changes the vendor names on items
or in the Purchase Log. **Print Phone List (PDF)** or **Save PDF…** makes a phone list
for the office wall, without account numbers or notes. Contacts are saved in the same
data file as the rest of the kitchen, so every backup has them.

**Conversion Quick Reference (0.3.18).** Inventory > **Tools ▾** > Conversion Quick
Reference. A look-up sheet only; it never changes recipes, costs or inventory. Tabs:
Basics, Baking & Dry Goods, Herbs & Spices, Fats & Oils, Dairy & Eggs, Starches & Grains,
Pans & Scoops (hotel pan sizes and capacities, sheet tray cutting yields, scoop sizes),
and Meat Cuts (IMPS item numbers for Beef, Pork, Lamb and Poultry, with lamb weight ranges in pounds). On Meat Cuts, the Beef, Pork and Lamb tables head the item number column **NAMP #**, and a **Poultry (33)** button after Lamb opens 33 common poultry cuts.
Each row says where its number came from: Gisslen, The Book of Yields 8th Edition, the
average of the two, or the developer's sheet. Search looks across every tab.

**Labels.** Every label and column header is in Title Case, and every list
column is wide enough to show its whole header.

**Inventory.** Six storage areas in tabs: Dry, Cold, Freezer, House-Made, Bar,
Chemical. Add, edit (or double-click) and delete items. Lists are alphabetical.
A *Recipes ›* button next to Export SDS List opens Recipe Manager. The bar at
the bottom of Inventory shows this tab's on-hand dollar total and All Inventory.
Deleting an item does not delete your recipes; if it is still used on a dish,
take it off that dish first, then delete it. Par is typed by you, in the unit
the item is counted or bought in. Leave it
blank for no par. A row turns red and says LOW only when a par is set and on
hand is below it. House-Made items never have a par. Purchased items show the
reminder “Check the vendor label for allergens.” Every item has one *Allergens*
box under Description: type your own (comma-separated, e.g. Milk, Wheat) or tick
the U.S. Big 9 from its list (Milk, Eggs, Fish, Shellfish, Tree Nuts, Peanuts,
Wheat, Soy, Sesame). Inventory shows a short Allergens column. Number boxes say what is wrong in plain words if you
type something that is not a number.

**Counted items and cans.** Add Item has one *Bought as* row: how many you buy,
what each one is, the size of each and the price (12 bottle of 250 mL for $36.00,
or 1 bag of 25 kg for $21.50). The live line under the row works out the total and
the cost per bottle, per litre and per mL. Pack count starts at 1. The amount
stored in the file is still the total the price buys (3,000 mL for 12 × 250 mL),
so older items keep the same unit cost. *Label net weight* and *Drained weight*
(cans) each take a number and a unit (g, kg, oz, lb). *Par* is in the item's own unit, shown next to
the box. *Yield %* is typed as 80 for 80%. In a recipe's Add Ingredient box such
an item offers g, kg, oz, lb, each, dozen, case and can. Weights are costed from
the drained weight (or the net weight if there is no drained weight). Example: a
case of 6 #10 cans at $45.00 is $7.50 a can; with a 2 lb drained weight that is
$3.75 per lb.

**One list of units.** On Hand, the Bought as pack unit and the size of each use
the same standard list in every storage area, in this order:
g, kg, oz, lb, mL, L, fl oz, qt, gal, each, dozen, can, bottle, case, half case,
keg, half keg, bag, box, pack. A case is your Pack Count; a half case is half of
it; the others are one container each. Recipe lines also offer tsp, tbsp, cup and
pt. Old names from earlier versions (btl) are changed to the new ones (bottle) when
the file is opened, after a safety copy is saved in the snapshots folder. U.S. volumes use the exact
legal sizes (1 fl oz = 29.5735295625 mL; a tsp is 1/6 fl oz, a tbsp 1/2, a cup 8, a
pint 16, a quart 32, a gallon 128). A unit that cannot convert for costing (weight
vs volume, or each without a pack or can weight) can still be chosen; on Save a
plain message explains what is needed. Price boxes show your Settings currency sign
and two decimals (45 shows as 45.00). Milliliters are written mL; typing ml still
works.

**Weight and volume from the label.** BrigadeOS never guesses that 1 mL weighs 1 g.
Type the *Label net weight* on any item (a bottle of beer, a jar of oyster sauce, a
case of BBQ sauce). When the item also has a volume for one (Purchase Weight or
Volume of 1 L, or a Pack Size like 1 L bottle), it can go in a recipe as g or mL and
both cost right: beer bought as 1 L for $5.00 with a label of 1,150 g is $5.00 ÷
1,150 g = $0.0043 a gram, so 462 g is $2.01. Without both numbers, a weight on a
volume item (or the other way round) gets a plain message saying to add the label
net weight.

**Right-click menus.** Right-click any list (ingredients and method on a dish,
every Inventory tab, Cost Cards and Recipe Manager, Inventory Count, Order Sheet,
Yields) for Edit and Delete (Delete always asks first), plus Insert Above / Below
and Move Up / Down where the order matters. Click anywhere else, or press Esc, to
close the menu. The Menu key or Shift+F10 opens it from the keyboard.

**Keyboard.** Up and Down move through every list (inventory, dishes and recipes,
ingredients, method steps, count, order sheet) and through the home menu. In a
form or popup they move between boxes, the same way Tab and Shift+Tab do — they
do not change a closed drop-down, so a unit cannot jump by accident. Click a
drop-down, or press Alt+Down or F4, to open the list; then Up, Down and Enter
pick. A popup's first box is focused when it opens, so arrows work immediately.
In a type-to-search box, Down opens the list. In a multi-line notes or method
box, Up and Down still move between lines. On Inventory Count, Up and Down walk
the shelf list even while you type in the On hand box. In a popup, Tab also
moves, Enter saves (except in a multi-line text box) and Escape closes. Enter
opens or edits the selected row on a list. Left and Right move the cursor in the
text; at the start or end of the text they go to the box before or after. On the
Baker's Percentage page, Up and Down stay in the same column, like a spreadsheet.

**Type to find an item.** In Add Ingredient, and when linking a House-Made item to a
recipe, type the start of a name (t or T for tomato; it is not case-sensitive).
Items that start with what you typed come first, then names that contain those
letters. More letters narrow the list (tom). Esc clears. Down and Enter pick from
the list. A name that is not in the inventory cannot be saved.

**Buying by volume, bar pours, SDS.** *Purchase Weight or Volume* takes a weight
or a volume (L, mL, gal, fl oz ...): what the price buys. Chemical and Bar items
start in L. A bottle, keg and half keg each count as one container. On a Bar item, type
a pour size to see the cost of one pour and the number of pours (a $30.00, 750 mL
bottle with a 1.5 fl oz pour: $30.00 ÷ 750 = $0.04 a mL, × 44.36 mL = $1.77 a
pour, 16.9 pours; a $120 half keg of 15.5 gal with a 16 fl oz beer: 124 beers at
$0.97). On a Chemical item, paste the SDS web link (from the maker or the vendor).
**Export SDS List** on the Inventory screen makes one PDF of every chemical: Item,
Vendor, Storage Area and SDS Link, to print for the SDS binder or the chemical
shelf. The links in the PDF are clickable. The Inventory SDS column says Link when
a web link is saved. On the Chemical tab, the SDS column says **None Yet** when no
SDS link is saved.

**Yields (Inventory > Yields).** A reference list in three tabs: Meats &
Seafood, Fruits & Vegetables, Pastas & Grains. Trim Yield % (AP to EP, never
over 100%) is what goes in an item's Yield %. Cooked Yield % (dry rice, pasta,
beans to cooked weight) can be over 100% and stays in its own column. Change
any number, add your own items, delete rows, Print or Save PDF. Added items sit
alphabetically in their category. Source is a drop-down of common names that
also takes anything you type (for example "My trim test"); it is on the page
and on the PDF. USDA figures are cited to USDA Agriculture Handbook No. 102
(Matthews & Garrison, 1975, public domain).

**Baker's Percentage.** Flour is 100%; every other ingredient is its weight ÷
the flour weight × 100. Type the weights and the %s work out as you type: flour
600 g, beer 462 g, salt 12 g, yeast 4 g gives 100%, 77%, 2% and 0.67%, total
179.67%. There are 12 ingredient rows; each one is a search box over your Inventory,
and you can still type any name. The flour line is the one with "flour" in its name
(or the first line); tick Flour to pick it yourself, or tick more than one for two
flours. The Total line is always in view; **Show the Math** opens every step and
**How It Works** opens the short how-to. Or type %s plus a **Flour Weight (Scale)**
and press Work Out Weights. **Loaf/Rolls** and **Weight of Each**: type how many,
and Weight of Each is the total dough ÷ that number (when you scale the flour, type
the new count yourself). The box on the right is a preview of the recipe. Name it
and press **Export to Recipes** (top right): every ingredient has to be an Inventory
item (no price needed), or a box lists what is missing and nothing is saved. It saves
as a House-Made prep recipe you can use inside loaves, rolls, burgers and sandwiches.
Nothing is saved until you press Export to Recipes.

**Vendor sells by.** On a purchased item you can type the case the vendor
sells, as an amount and a unit (for example 40 lb, or 20 kg). The unit may
differ from the item’s own unit; kg and lb, L and gal and so on convert
exactly. When it is set, the order is rounded up to whole cases: par 20 lb,
15 lb on hand, 40 lb case = order **1 case (40 lb)**. When it is blank, the
order is rounded up to the item’s whole unit. It shows on the Order Sheet, the
Inventory Count “To order” column, and the printouts. House-Made items ignore
it.

**Recipe Manager and Cost Cards.** Each dish is one record with two views.
Switch with the Cost Card / Recipe buttons. Costed ingredients come from
inventory and show in both views; change an amount in either view and both
update. The Recipe view also takes uncosted lines (“salt and pepper to
taste”, or “Water” with an optional amount and unit such as 450 g). They also appear
on the Cost Card as a line with the amount, $0.00 and the note “covered by Q-factor”;
they never enter the food total. Batch yield is worked out automatically as the sum
of ingredient amounts that convert to the yield unit (including uncosted lines). You
can type a different number (for example after baking loss) and press Back to
automatic. In the Recipe Manager the buttons say
*New recipe* and *Recipe name*; on Cost Cards they say *New dish* and *Dish name*.
Press *Inventory ›* next to the Recipe Manager title, or next to the Recipe button
on a Cost Card or Recipe, to jump to Inventory and fix a price. On the Recipe
Manager list, *Cost Cards ›* (next to *Inventory ›*) opens the Cost Cards list; on
Cost Cards the same button says *Recipes ›*. The back button on a dish says
*‹ Recipes* on both views. Portions can be worked out automatically
(batch yield ÷ serving size) when both are a weight or both are a volume; type
your own count if you want, then press ↺ Reset to return. Tick *Prep / Sub-Recipe
(Not Sold Directly)* on a batch you do not sell on its own to highlight Batch
Cost and Cost per Yield Unit and hide the selling-price figures, or *Batch /
Catering (Tray / Pan)* for a tray or pan you sell as a whole. The two ticks are
mutually exclusive.

The Cost Card shows each ingredient's Yield % beside its Unit Cost. Unit Cost
is the EP cost: AP price ÷ Yield % ($10.00/kg at 80% = $12.50/kg).

Cost card math: line total = unit qty × unit cost; food total = sum of lines;
Q-factor money = food total × Q% (default 8); total after Q-factor = food
total + Q money; portion cost = total after Q-factor ÷ portions; suggested
selling price = portion cost ÷ COGS% (default 32); Gross Profit at that price
= suggested selling price − portion cost. An optional Menu price box lets you
type the actual menu price. When it is filled in, the card also shows the real
food cost % (portion cost ÷ menu price) and the Gross Profit at that price.
When it is blank, only the suggested figures show.

**Menu.** A selling list in tabs: Mains, Appetizers, Sides, Desserts, Beverages, and Batch / Catering. Each item links to a Cost Card or an inventory item (a bottled beer, a can of soda) and can include sides or add-ons, whose cost and allergens roll into the plate. The list shows EP cost, menu price, food cost %, margin, and, after you press *Enter Sales…* and type a period (Dec 2026), units sold and a BCG class (Star, Plowhorse, Puzzle or Dog), worked out separately in each a-la-carte tab with the 70% rule. Batch / Catering shows batch cost, selling price, cost % and gross profit.


Purchased items cost by EP: price ÷ amount bought ÷ yield %. House-Made items
cost per L or kg; link a recipe (or press “Make House-Made item”) and that
cost becomes the recipe’s food total ÷ its batch yield, so price changes flow
through.

Method steps have an optional temperature (°C or °F, the other shown beside
it) and time, a notes box, a hand-typed Station, and a holding temperature.
Press **+ Add step** (always visible), double-click a step to edit it, or
right-click a step for Edit, Delete, Insert step above, Insert step below,
Move up and Move down. Cancel always just closes the box.
A highlighted *Contains:* line right under Ingredients lists every allergen in
the dish, rolled up from each ingredient's Allergens box (House-Made items
included); it is on the Cost Card and on printouts too. An optional
*Cross-contact* note (shared fryer, shared grill) sits above Step 1 and prints
with the method. A baked item such as ciabatta can be turned into a House-Made
inventory item with **Make House-Made item**, then added as an ingredient in a
sandwich so the sandwich is costed from the loaf. **Scale…** works from the main
item only: pick the main item (right in the box if
the dish has none), type the new amount and a unit of the same kind (weight with
weight, volume with volume, counts with counts), and factor = new ÷ original.
Both U.S. and metric work and they mix: 2 lb scaled to 5 kg is a factor of 5.51.
Every ingredient is multiplied by the factor and stays in its own unit, rounded
the way a cook reads it (counted items scale by the factor too, uncosted lines with
an amount scale, lines with no amount stay as written). A preview in the box shows
every line before and after. A weight cannot scale to a volume: the box says so in
plain words. Save PDF prints a scaled recipe or cost card for the binder; the
saved (base) dish is unchanged. Print opens a PDF in your PDF
viewer; Save PDF… saves it (Downloads by default). “Show units” switches the
screen and printout between Metric and U.S. It only changes the display,
never the numbers you typed.

**Inventory Count.** One tab per storage area. Click an item, type what is on
the shelf, press Enter: it saves and moves to the next item. Print or Save
PDF makes a count sheet, one page per area, with a blank “Counted” column.

**Order Sheet.** Purchased items with a par that are below it, grouped by
vendor (A–Z, items with no vendor last under “No vendor entered”). Each line:
item, par, order quantity. Order quantity = par − on hand, rounded up to a
whole unit (or a whole case when Vendor sells by is set), never below zero. An
item is listed only when it has a par **and** what is on hand is below that
par; when nothing is listed the sheet says why.
House-Made items are never listed. The app only makes the PDF; you email it
yourself.

**Settings & Backup.** Restaurant name, currency (can be changed; a warning tells
you prices are not converted), and the
page size used for every printout and PDF (A4 is the default; Letter is the
other choice). Change page size here only. **Back Up Now** saves a dated copy
(default `~/BrigadeOS/backups`). You can choose another folder or a USB
stick. **Restore** from a backup file or an automatic restore point asks
first and saves a safety copy of your current data. The last backup date is
shown, with a gentle reminder after 7 days without a backup. Automatic
restore points (one a day, the newest 10) are kept in `~/BrigadeOS/snapshots`.
Nothing leaves the computer.

**Korean won (₩).** Pick ₩ in Settings and every price shows in whole won with
commas and no decimals, like ₩1,395. It always rounds up to the next whole won, so
a plate is never under-costed (₩1,394.2 shows as ₩1,395). Only the display rounds:
the exact number is kept, so a pinch of salt still adds its real cost. US dollars
stay the default.

## Bug reports

If something in BrigadeOS is not working right, you can email a bug report or send
feedback to `brigadeos.app@gmail.com`. You do not need a GitHub account to do that.
The project home is [brigadeos.org](https://brigadeos.org). The same address is in
the app under **How to Use BrigadeOS** > **Found a bug?**

## Tests

    python3 -m unittest discover -s tests -v

(The GUI tests are skipped when there is no display. The real-keypress tests need
`xdotool` and a window manager; the icon checks need Pillow.)

## Tech notes

Python + Tkinter (built into Python) + SQLite (built into Python). No
third-party packages. `tools/seed_demo.py` and the `tools/make_screenshots*.py` scripts
make a throwaway demo database and screenshots. `tools/make_icon.py` redraws
the tall toque as a clean SVG and PNGs in `brigadeos/assets/icon` (it needs
rsvg-convert and Pillow; the app itself does not). The 16, 24, 32 and 48 px icons
are drawn pixel by pixel so the taskbar icon is sharp.
The starting Yields list is `brigadeos/data/yields_seed.csv`. `tools/make_screenshots_031.py` also
regenerates the picture bundled with the tutorial page
(`brigadeos/assets/add-item-green-beans.png`).

## License

GNU General Public License v3.0 or later. See `LICENSE`.


## Optional Nutrition Add-on (USDA SR Legacy, April 2018)

Open **Nutrition** on the Home menu to link inventory items, so recipe pages, Cost Cards
and recipe PDFs show per-portion calories, protein, fat, carbs and sodium. Pick an item
and press **Search USDA…** to find its food in the USDA list.

BrigadeOS opens and runs normally without the USDA food database. To search
and link purchased inventory items on the **Nutrition** screen, place the
optional `usda_sr_legacy.db` add-on file in `~/BrigadeOS/usda_sr_legacy.db`
(next to your `brigadeos.db`) or in the app's `addons/usda_sr_legacy.db`
folder (or point `BRIGADEOS_USDA_DB` at it). You can build it from the
official USDA FoodData Central SR Legacy (April 2018) CSV release with:

```bash
python3 tools/build_usda_addon.py <sr_legacy_csv_dir> addons/usda_sr_legacy.db
```
