# Changelog

## 0.3.31-beta (2026-12-30) - Contacts list

**New: Contacts**
- **Contacts:** Inventory > **Tools ▾** > **Contacts...** opens one list for vendors,
  supervisors, staff, service companies (repair, hood cleaning, pest control) and others.
- Every contact has a name, type, company, job title, phone, email and notes. Company and
  Job title are two separate boxes, side by side in Add Contact and Edit Contact, and both
  show in the details panel. Staff covers both front of house and back of house. Vendors
  also have an account number, order days, delivery days, an order cutoff time and a
  minimum order. Those boxes show only when the type is Vendor.
- The list is grouped by type and sorted A to Z inside each group. Vendors are sorted by
  company, then by name.
- Every row reads the same way: Pin, Name, Company, Job title, Phone. A vendor with no rep
  name shows the company under Name.
- A Contacts list saved with the earlier single Company / role box is upgraded when it
  opens: the old text moves into Company, and Job title starts blank.
- Click the **Pin** column, or **Pin to Top** in the details panel, to pin a go-to contact.
  Pinned contacts move to a **Pinned** group at the very top and show only there.
- For a pinned contact, the button in the details panel says **Unpin**, the same as the
  right-click menu.
- **Search** finds contacts by any field, including Company and Job title. Click a contact
  to see its details beside the list.
- **Delete** asks first. Deleting a vendor contact never changes the vendor names on
  inventory items or in the Purchase Log.
- **Print Phone List (PDF)** makes a phone list for the office wall, with each contact's
  company and job title. It leaves out account numbers and notes.
- Contacts are saved in the same data file as the rest of the kitchen, so every backup has
  them. Older data files get an empty Contacts list, and nothing already saved changes.

**Fixes**
- **Contacts:** Add Contact and Edit Contact show the beginning of a long value, like an
  email address, when the box opens and after you leave the box.
- **Contacts:** the Email box in Add Contact and Edit Contact is a little wider.
- **Contacts:** the Type drop-down no longer keeps its text highlighted after you pick a
  type or when the box opens.

**Tests**
- 26 new tests cover the Contacts list, upgrading older data files, backup and restore,
  the printed phone list and the Add/Edit Contact box.

Cooked up by Robert & Grok Bot

## 0.3.30-beta (2026-12-29) - Small screens and Windows 125% scaling

**Small screens (1024 x 768)**
- **Recipe Manager and Recipe Book header:** **Hold At** and its °C/°F unit moved to the
  second row, under **Batch Yield**, so the top row fits. The Prep / Batch note now sits
  beside the Prep and Batch tick boxes it explains.
- **Cost Card:** **Batch Yield**, its unit and **Reset** are grouped together, so Reset
  stays right beside the unit box. Every column through **Main Item** now shows.
- **Conversion Quick Reference:** every tab name shows in full. On narrow windows the
  tabs use tighter side spacing. On the **Starches & Grains** tab, the column headings
  use three short lines with the same meaning.
- **Nutrition:** every column through Sodium shows, and the headings are no longer cut
  short. A side-to-side scroll bar only shows if the columns still do not fit.
- **Prime Cost & P&L:** on the Week, Quarter and Year views, **< Prev**, the period and
  **Next >** move to their own row when the window is narrow, so **Next >** is always
  reachable.
- **Catering:** the event name at the top right shows from its start, and when space is
  tight it is trimmed at the end with "…".

**Windows 125% scaling and short windows**
- **Nutrition:** the column headings fit.
- **Cost Card:** the notes under the totals panel can be read in full. The totals panel
  scrolls when the window is short, and only shows its scroll bar then.
- **Catering Cost Card:** the **Balance due** line always shows. The menu list above it
  shows fewer rows on a short window and still scrolls.
- **Settings & Backup:** the bottom of the page is reachable. The page scrolls when the
  window is short, and only shows its scroll bar then.

Wide screens look the same as before.

**Fixes**
- The USDA match window no longer logs a hidden error when it is resized.

**Tests**
- The menu price and edit item dialog tests check each control inside its own dialog
  window, so they no longer fail when a dialog opens partly outside the main window.
- 9 new tests cover the small-screen and short-window fixes.

## 0.3.29-beta (2026-12-28) - Degree symbol button and right-click Insert °

**Degree symbol (°)**
- **Add / Edit / Insert Step** and recipe **Notes** (Recipe Manager and Recipe Book) now
  have a small **°** button at the top right. It drops **°** where the cursor is, or
  replaces highlighted text, keeps focus in the box, and saves the same way typing does.
- Right-click any editable typing box and choose **Insert °**, right under **Select All**.
  That includes Cross-contact, Chef's Notes, Catering notes and printed wording,
  P&L week notes, and the rest. On a read-only box, **Insert °** is greyed out.

**How to Use and README**
- **How to Use** now lists **Insert °** on the right-click menu of a typing box, and the
  **°** button on Add/Edit Step and recipe Notes.
- **How to Use** and the README now match the app: **Sauces** on the recipe tabs, a
  **Prime Cost & P&L** section, Recipe Book listed above Baker's Percentage, and
  **None Yet** in the Chemical tab SDS column.

**Tests**
- The Home screen hover test is steadier.
- 21 new tests cover the degree symbol button and **Insert °**.

## 0.3.28-beta (2026-12-25) - Polish, SDS None Yet and Windows 11 taskbar icon

**Windows 11 taskbar icon**
- On Windows 11, the taskbar now shows the BrigadeOS toque instead of the Python icon.
  BrigadeOS sets its own app ID before the window opens, and puts the toque icon straight
  on the outer Windows window frame that the taskbar reads (`brigadeos/winicon.py`).
  The title bar gets the same toque. Linux and Mac icon handling is unchanged.

**Home screen**
- The dotted keyboard-focus outline on the Home buttons is gone. The button you tab to
  now gets a light gray tint (`#E8E8E9`) instead, so you can still see which button has
  keyboard focus.

**Chemical tab SDS column**
- When a chemical has no SDS link saved, the **SDS** column now says **None Yet**.
  The column is wider (80 px) so **None Yet** fits.
- A saved SDS link still shows **Link**.
- An older attached SDS PDF from 0.3.6 stays blank, so it is not marked **None Yet**
  by mistake.
- You can still save a chemical without an SDS link.

**Search USDA…**
- The **Match or Change USDA Food…** button is now **Search USDA…**.
- The new label is on Add Item and Edit Item, on the Nutrition screen (the button, the
  right-click menu, and the hint at the bottom), and in How to Use.

**USDA search**
- USDA search now ranks every match, so searching `salt` brings up `Salt, table`.

**How to Use: Purchased Pack**
- How to Use now notes that the **Purchased Pack** unit box can jump to a unit when you
  type a letter, or take your own pack size that is not on the list.

**Project home and contact**
- **How to Use BrigadeOS** and the README now name **brigadeos.org** as the project home,
  next to **brigadeos.app@gmail.com**.
- The note also says cooks can email a bug report or send feedback there, and they still
  do not need a GitHub account.

## 0.3.27-beta (2026-12-23) - Catering Client Menu

**Catering: Client Menu tab**
- **Catering** gets a fourth tab, **Client Menu**, next to **Checklist**.
- Build standing takeaway catering menu sheets for clients shopping around. Keep one or
  more sheets (**Sheet** list, **New Sheet…**, **Rename…**, **Delete Sheet**).
- Add menus (**Menu 1**, **Menu 2**, or rename any menu heading with **Edit…**) and add
  dishes linked to recipes. Write longer printed dish descriptions on the **Client Menu**
  tab without changing the recipe or the catering **Cost Card**.
- Each dish shows smaller per-serving macros (**Calories**, **Protein**, **Fat**,
  **Carbs**, **Sodium**) pulled automatically from the recipe's Inventory nutrition links.
  Long descriptions wrap cleanly in both the editor and the printed PDF.
- **Client printout rule:** **Print / PDF…** only prints finished macros. If a dish has
  unlinked or incomplete nutrition, the editor flags it with `*` so you can finish
  linking ingredients in Inventory, and the printed client PDF leaves that dish's macros
  blank (no asterisks or partial numbers).
- Each menu ends with **Price per person**, either **Typed in** or filled from a saved
  catering template (**Use Template Price**). **Quote PDF…** stays the contract, with its
  cost breakdown and no macros.

## 0.3.26-beta (2026-12-23) - Poultry and bug-report email

**Meat Cuts: Poultry**
- **Conversion Quick Reference** > **Meat Cuts** gets a **Poultry (33)** button after **Lamb**.
- The Poultry table lists the locked poultry buying list: Chicken, Rock Cornish Game Hen,
  Turkey, Duck, Goose, Squab, Quail and Pheasant. Columns are **Section**, **Item #**,
  **USDA #** and **Product Name**. Beef, Pork and Lamb stay as they were, with **NAMP #**.
- Click a poultry row to see the whole row under the table. When that row has a detail,
  the line ends with **Details:** and the detail text.
- Search looks across every tab, and finds poultry rows by bird, Item #, USDA # or product name.

**Bug reports by email**
- **How to Use BrigadeOS** has a short **Found a bug?** note near the top with the email
  address **brigadeos.app@gmail.com**. Cooks who do not have a GitHub account can email
  bug reports there. The same address is in the README.

## 0.3.25-beta (2026-12-23) - Nutrition

**Match USDA Food opens with an empty search box**
- **Match USDA Food** now opens with the **Search USDA** box empty and no foods listed.
  The note at the bottom reads **Type a few letters to search USDA foods.** Before, the box
  opened with the full item name already filled in, and names like "Greek Yoghurt" opened on
  "No matches found."
- The item name still shows in the window title and on the **Item:** line, so you can see
  which item you are matching.
- This works the same whether the window is opened from the **Nutrition** screen or from
  Inventory **Add Item** or **Edit Item**. The list still updates as you type, and
  **Search** and Enter still work.

**Inventory item nutrition section**
- **Add Item** and **Edit Item** get a collapsible **+ Nutrition** row under
  **+ Yield %, Label Net Weight & Drained Weight**. Collapsed, it shows the nutrition source
  in grey beside it. Expanded, it shows **Nutrition source**, the per 100 g **Calories**,
  **Protein g**, **Fat g**, **Carbs g**, and **Sodium mg** (display only), and
  **Match or Change USDA Food…**, **Clear Link** (only when linked or from label), and
  **Enter from Label…**, using the same popups as the Nutrition screen.
- On **Add Item**, nutrition can be picked before the first save. One **Save** saves the item
  and its nutrition together. On **Edit Item**, a nutrition change is held until **Save**;
  **Cancel** leaves the saved nutrition as it was.
- A House-Made item with a linked prep recipe shows **From prep recipe** and offers no
  match, label, or clear buttons there.
- The Nutrition screen stays as the checklist and can still link items.
- Fixed: right-clicking a row on the Nutrition list raised an error. It now opens the menu
  for the row clicked.
- **Match USDA Food**: the list updates as you type. **Search** and Enter still work. A blank
  search box shows no foods instead of the first 100.

**Home screen (two-column layout)**
- Moved the Home menu to a two-column layout with **Nutrition** on the right column
  (Left: Inventory, Recipe Manager, Cost Cards, Menu, Catering, Prime Cost & P&L;
  Right: Inventory Count, Order Sheet, Nutrition, Recipe Book, Baker's Percentage,
  Settings & Backup; Bottom wide: How to Use BrigadeOS).

**Nutrition screen & optional USDA SR Legacy add-on**
- New **Nutrition** screen listing inventory items with **Nutrition source**,
  **Numbers are**, **Calories**, **Protein g**, **Fat g**, **Carbs g**, and **Sodium mg**.
- Blank numbers mean not linked yet (never zero). Includes **All items** / **Not linked yet**
  filters, live search, **Match or Change USDA Food…**, and **Clear Link**.
- Purchased items match to USDA FoodData Central SR Legacy (April 2018) via an optional
  offline add-on (`usda_sr_legacy.db` in `~/BrigadeOS/` or `addons/`). BrigadeOS opens
  and works normally when the add-on is absent.
- House-Made items with a linked prep recipe show **From prep recipe** and open that prep
  recipe directly with **Open Prep Recipe ›** (**Clear Link** is disabled). Their per-100 g
  numbers are calculated from the prep recipe's raw ingredients divided by finished batch
  weight (typed yield overrides automatic yield; costing `yield_pct` and cooked yield are
  never applied; unconvertible lines stay incomplete rather than guessed). A USDA stand-in
  is allowed only for a House-Made item with no prep recipe.

**Recipe page, Cost Card, and Recipe PDF**
- Recipe page and Cost Card show a single **Per portion:** nutrition line directly under
  the dish name (for regular, Prep, and Batch / Catering recipes), with an asterisk when
  any ingredient is unlinked or cannot be converted to weight.
- Printed/exported Recipe PDF shows a **NUTRITION PER PORTION** five-card block and an
  incomplete footnote + ingredient asterisk when any line is missing.
- Recipe Book, Menu / Menu Mix, Catering, and Catering Quote PDF stay without macros.
- Nutrition math is completely separate from costing formulas, inventory yield costing,
  and Prime Cost & P&L.

## 0.3.24-beta (2026-12-21) - Purchase Log, plain 8-4 shifts, Repeat Week, Windows polish

**Invoices & Purchases (Purchase Log)**
- **Enter Sales & Invoices...** is now **Enter Sales & Purchases...**, with two tabs:
  **Daily Sales** and **Invoices & Purchases**.
- **Daily Sales** keeps the Sun-Sat grid for **Food Sales** and **Beverage Sales** with live
  Week Totals, the optional Week Food Cost Override, and Month Inventory & Deductions.
- **Invoices & Purchases**: log each invoice or receipt as it comes in: Date, Vendor / Source
  (Prime Vendor, Coca-Cola, Local / Specialty, Grocery Run, or your own), Type
  (**Food - Direct**, **Food - Storeroom**, **Beverage**), Amount, and an optional
  Invoice # / Note. Show **This Week** or **This Month**, and **Edit** or **Remove** a row.
  A totals strip shows Food - Direct, Food - Storeroom, All Food Purchases and Beverage.
- **Week food cost** = Daily Pull Sheet pulls (excluding Transfer and Staff Meal) + Food - Direct
  purchases. Storeroom deliveries are not added to the Week, so they are never counted twice.
- **Month food cost** = Beginning Food Inv + all Food Purchases (Direct + Storeroom) - Ending
  Food Inv - Staff Meals - Comp Meals. Beverage cost uses Beverage purchases.
- Kitchens updated from 0.3.23: old daily Direct Food Invoices and Beverage Invoices totals are
  moved into the Purchase Log once (vendor "Imported daily total"), so they show up and can be
  edited there, and nothing is counted twice.

**Weekly Schedule**
- Plain shifts without a/p, like **8-4**, **7-4**, **9-5**, **10-6** and **11-7**, now read as
  daytime shifts: 8-4 = 8 hours, 7-4 = 9 hours. 24-hour overnight shifts like 22:00-06:00 and
  6p-2a still work as before.
- Typo separators such as 8t-4p, 8s-4p, 8o-4p or 8a-4o are now refused with a clear message.
- New **Repeat Week** button beside **Save Schedule** copies last week's shifts into this week.
- The dotted focus ring no longer stays around **Lock Week** after clicking it.

**Windows laptop & screen polish**
- BrigadeOS remembers the main window size, position and maximized state, and keeps it on the
  screen and above the taskbar.
- Windows taskbar and popup title bars show the BrigadeOS toque icon instead of the Python icon.
- **Labor & Schedule** opens at 920x600; **Close** stays visible, and the Employees buttons
  (Add Employee, Edit, Toggle Active, Remove) are above the table so display scaling cannot
  push them off-screen.
- Money boxes (Pay Rates, Month Inventory & Deductions, sales) select what is there when you
  click or tab in, so typing 8000 over 0.00 replaces it.

## 0.3.23-beta (2026-12-21) - Prime Cost & P&L

**Prime Cost & P&L**
- New **Prime Cost & P&L** button on the Home screen (#10, after Catering).
- Single-column SHA601 P&L layout with **$** and **% of sales** and collapsible **+/-** sections:
  Sales, Cost of Sales, Gross Profit, Labor, highlighted **PRIME COST** (Cost of Sales + Labor),
  Other Controllable Expenses, Controllable Income, Non-Controllable Expenses, Operating Income,
  and Net Profit.
- Switch between **Week | Month | Quarter | Year** with **< Prev** and **Next >** navigation:
  - **Week food cost** pulls from the Daily Pull Sheet (excluding Transfer and Staff Meal lines)
    plus Direct Food Invoices, with an optional manual override.
  - **Month food cost** uses Beginning Inventory + Food Purchases - Ending Inventory - Staff/Comp
    Meals, pre-filling from Inventory Count valuation when available while allowing manual edits.
  - **Quarter** and **Year** views are read-only sums of their months. **Year** view includes a
    **Quarterly Breakdown (Q1 - Q4)** table right below Net Profit.
- **Enter Sales & Invoices...**: Sun-Sat weekly grid for Food Sales, Beverage Sales, Direct Food
  Invoices, and Beverage Invoices with live weekly totals, plus Month Inventory & Staff/Comp Meals
  and Week Food Cost override.
- **Labor & Schedule...** (no wages on screen or print): Employees list and Sun-Sat Weekly Schedule
  with shift parsing (e.g. '8a-4p', '8', 'Off'), Week Lock (notes stay editable), cross-month
  split by actual days worked, and landscape **Print Schedule PDF** with hours only.
- **Pay Rates...** (opened from inside the P&L Labor section): hourly wages, monthly or annual
  salaries (split into weeks), Payroll Taxes & Benefits %, and a plain-English **Show the math**
  breakdown.
- **Other & Non-Controllable Expenses**: starter restaurant groups and lines with **Add Line**,
  **Remove**, and **Add Group**. Removing a line or group affects current and future months only
  and keeps historical saved months intact.
- **Targets & FY...**: set yellow (warn) and red (over) target percentages for Food Cost, Beverage
  Cost, Labor, and Prime Cost (colors appear only when out of tolerance), plus a **Fiscal Year
  starts** month selector (default January; e.g. October for FY27 Q1-Q4).
- **Save PDF** (all sections expanded, labor totals only with no individual pay rates, color flags,
  Prepared by + signature line, and Q1-Q4 breakdown on Year PDF) and **Export Excel...** (valid
  .xlsx workbook with a second **Quarterly Breakdown** tab on Year view).
- Saved in new tables in the same data file; older files upgrade safely and backups carry all P&L data.

## 0.3.22-beta (2026-12-21) - Meat Cuts NAMP #, Purchased Pack jump on Windows, Windows fixes

**Meat Cuts**
- The item number column in Conversion Quick Reference > Meat Cuts is now headed
  **NAMP #** instead of Item # (Beef, Pork and Lamb). The full row under the table uses
  the same name. The numbers themselves are unchanged.

**Purchased Pack unit box**
- Fixed on Windows: with Num Lock on, typing a letter in the closed Bought As >
  Purchased Pack box typed the letter into the box instead of jumping to the unit.
  Windows counts Num Lock as a key flag that the box took for Alt, so it let the letter
  through. It now jumps to the unit like the other unit drop-downs (c for cs, b for btl).
- A pack size you typed yourself that is not on the list (like "750 mL bottle") is still
  edited letter by letter, and a character that starts no unit is typed as usual.
  Ctrl and Alt shortcuts are still left alone.

**Windows**
- First-time setup (Welcome to BrigadeOS) now opens in the middle of the main window.
  Before, on Windows it opened in the top-left corner of the screen.
- New `create_windows_shortcut.bat` in the BrigadeOS folder. Double-click it once and it
  puts a BrigadeOS shortcut with the toque icon on the Desktop, so the icon no longer has
  to be set by hand. If the folder is moved, double-click it again.

## 0.3.21-beta (2026-12-17) - Daily Pull Sheet

**Daily Pull Sheet**
- New **Daily Pull Sheet...** in Inventory > **Tools ▾**, after Conversion Quick Reference.
  **‹ Inventory** goes back. A daily record of what was pulled from storage. It is a log
  only: it never changes Inventory on hand, Inventory Count, the Order Sheet or any cost.
  Storeroom items only (Chemical items are left out); directs (produce, dairy, eggs, fresh
  fish) stay off the sheet.
- **Print Sheet** and **Save PDF…** make the sheet to hand out, with no prices: Date, Shift
  (AM / PM boxes), Pulled by, Checked by, and 24 lines with #, Station, Location, Item,
  Unit, Qty Pulled, Qty Returned and Initials. The chef's high-cost items print first;
  the rest are empty lines to write in. On paper, write T in Station for a house-made
  transfer and SM for a staff meal. Page size comes from Settings.
- **Pre-Filled Lines...** picks the high-cost items printed on every sheet (up to 24),
  sorted by storage area like the Inventory tabs.
- Type the sheet back in with **+ Add Line**, **Edit Line** (or double-click) and **Delete
  Line**. Line numbers match the paper; a pre-filled line starts with its item, location
  and unit. Each line has Shift, Station, Location, Item (pick from Inventory or type a
  handwritten name), Unit (the item's unit or cs, so a partial case is fine), Qty Pulled,
  Qty Returned and Initials, plus a **Transfer** tick (house-made, logged but kept out of
  food cost so nothing counts twice; ticked by itself for a House-Made item) and a
  **Staff Meal** tick (kept for a later P&L employee meals line).
- Net = Qty Pulled - Qty Returned shows in the app only. **‹ Prev Day** / **Next Day ›**
  and the date box go through the days; the Shift box shows All, AM or PM lines.
  Pulled by and Checked by save for each day.
- A read-only note shows the planned P&L check (not built yet, no numbers): expected
  ending = beginning + purchases - net pulls; variance = actual count - expected; each
  kitchen sets its own target, and it never replaces the count.
- Saved in two new tables in the same data file. Older files open as before and get the
  empty tables; backups and restores carry the pulls, and an older backup restores fine.

## 0.3.20-beta (2026-12-16) - Copy as New Dish, Chef's Notes restore fix

**Copy as New Dish**
- New **Copy as New Dish** button on Recipe Manager, between Delete and Portion
  Calculator. Highlight a recipe and press it to make a copy with a new name, for a
  variant such as Sample Carrots Lyonnaise from Sample Glazed Carrots.
- A small box asks for the new name. It starts as "<name> (copy)", or "<name> (copy 2)",
  "(copy 3)"... when that name is already used. A name already in Recipe Manager is
  refused (capitals and extra spaces do not count), and the box stays open so you can
  pick another name. Enter copies, Esc or Cancel closes without copying.
- The copy gets the ingredients, the method steps, and the recipe's settings: portions,
  yields, Station, Category, Section, the Prep and Batch / Catering ticks, Q-factor,
  COGS %, menu price and notes. The Scale main item is pointed at the copy's own
  ingredient line, so Scale works on the copy. The copy gets its own Cost Card, worked
  out live from Inventory.
- Not copied: the House-Made inventory link, Menu items and catering lines, which stay
  with the original. The original recipe is not changed.
- The new copy opens right away so you can change it.

**Chef's Notes**
- Fixed: if the Chef's Notes pad was left open while a backup was restored, closing the
  pad afterwards saved the old notes over the restored ones. A finished restore now
  closes the open pad without saving and opens it again with the restored notes.

## 0.3.19-beta (2026-12-16) - Portion Calculator, Meat Cuts, Chef's Notes

**Portion Calculator**
- New **Portion Calculator…** button on Recipe Manager, next to Delete. It opens with the
  highlighted recipe already picked (the recipe drop-down changes it), with
  **‹ Recipe Manager**, **Recipe ›** and **Cost Card ›** buttons.
- Type the guests and pick how you portion it:
  - **Each** (1 guest = 1 piece): batches = guests ÷ the portions one batch makes.
  - **Pan cuts**: pick the pan; cuts per pan start at full 24, half 12, third 8 (editable,
    not from the book); any other pan, you type the cuts. Pans are rounded up. Type how
    much one piece weighs and batches come from the batch yield.
  - **Scoop or weight**: type the served weight and the net food weight in one pan.
    Portions per pan are rounded down, pans rounded up, and the pan's nonspill quarts from
    the Book of Yields show so you can check by eye that it fits.
- Food cost is read live from the recipe's Cost Card (total and per guest), so it follows
  AP price changes. **Show Me the Math** walks through each step in plain words.
- **Save PDF…** (dated) and **Print** use the same scaled recipe PDF as Scale…, with a
  Portion Plan block on top. The saved recipe is never changed.
- Not built yet (not confirmed): a cooked-yield factor and grams auto-convert.

**Conversion Quick Reference**
- New **Meat Cuts** tab after Pans & Scoops: IMPS item numbers to give your meat purveyor,
  Beef (128), Pork (72) and Lamb (62). Lamb shows weight ranges A to E in pounds; an empty
  spot on the chart shows a dash, and words like Random or Amount as Specified stay as
  printed. The tab and its items are in the Search across every tab.
- New **Chef's Notes…** button at the top right: one notes pad for your own tips. **+ New
  Note** puts today's date at the top (like Dec 16, 2026), Search marks every match, and it
  saves as you type into your data file, so it is in every backup. The reference tables
  stay read-only.
- The whole-row line under each table is now bold.

**Home screen**
- The "OS" in the BrigadeOS logo is now deep crimson (#8B1E2D).

## 0.3.18-beta (2026-12-15) - Conversion Quick Reference, Sauces section, small fixes

**Conversion Quick Reference**
- New look-up sheet under **Inventory > Tools ▾ > Conversion Quick Reference**. It only
  shows numbers; it never changes recipes, costs or inventory.
- Seven tabs: Basics (weight, volume, U.S. measures, temperature, fractions), Baking &
  Dry Goods, Herbs & Spices, Fats & Oils, Dairy & Eggs, Starches & Grains (raw to cooked),
  and Pans & Scoops (hotel pan sizes and capacities, sheet tray cutting yields, scoop
  sizes).
- Each row says where its number came from: Gisslen, The Book of Yields 8th Edition, the
  average of the two where the books disagree, or the developer's sheet.
- Pans & Scoops notes three likely misprints in the book: the long half shallow
  (shotgun pan) nonspill capacity is 2.5 qt, not the printed 25.0; the 3 x 2 sheet tray
  cut is 78 pieces, not the 778 printed in the metric table; and the sixth deep 1.4 qt is
  kept as printed but marked "looks off". The long half pans are marked as shotgun pans,
  cut lengthwise.
- Search looks across every tab; click a row to see the whole row and its note under the
  table. The window fits a 1024-wide screen without scrolling sideways.

**Sauces section**
- Recipe Book and Recipe Manager have a new **Sauces** tab. The order is now Mains,
  Appetizers, Sides, Sauces, Desserts, Beverages, then Batch / Catering and Prep on Recipe
  Manager, then Other. Recipes already saved stay in their current section until you move
  them. The Menu tabs are unchanged.

**Catering**
- **Go to ▾** at the top, after the existing buttons, jumps to Recipe Manager, Cost Cards
  or Inventory. The event is saved first.
- Client budget and Deposit paid show a $ (or your currency sign) in front of the box.
- A gray hint under Final count due: "Last day to give the final guest count."

**Recipes**
- Method step times can be a range, like 10-15 minutes. Plain numbers saved before still
  work and show the same as before.
- On Add Step, Ctrl+Enter saves (Enter still starts a new line in the step text).
- Enter saves a popup from a closed drop-down too, such as the unit box in Recipe Book's
  Edit Ingredient. The Menu > Add Side popup saves on Enter.
- The two **↺ Auto** buttons (Portions and Batch Yield) are now **↺ Reset**. Rest the
  mouse on one to see: "Throws away your typed number and goes back to the automatic
  one."

**Fixes**
- Right-click Copy / Paste in a box that was just rebuilt or closed (for example the
  Recipe Book search box) no longer shows the "could not finish" error.

**Housekeeping**
- A personal name was removed from the code, tests and docs; it now says "developer" or
  "sample" where it fits.

796 tests (5 known display-environment failures on this test computer).

Cooked up by Robert & Grok Bot

## 0.3.17.1-beta (2026-12-09) - Bought As keyboard fix

Small fix for the **Bought As** row on Inventory's Add Item and Edit Item.

**Purchased Pack unit box**
- Type a letter and the box jumps to the unit that starts with it (c for cs, b for btl),
  the same as the other unit drop-downs. Before, with the list closed, the letter was
  typed into the box instead ("ea" became "cea"). With the list open it already jumped.
- A pack size you typed yourself that is not on the list (like "750 mL bottle") is still
  edited letter by letter, and a character that starts no unit (like 7) is typed as usual.

**Arrow keys**
- Left and Right now move straight from box to box along the Bought As row, the same way
  they move from Vendor to On Hand to Par above it. Before, in the Bought As boxes they
  first walked the text cursor through the "1" or "cs" (and past the selected text), so it
  took a few presses to reach the next box. Up and Down are unchanged.

758 tests (2 known display-environment failures, same on 0.3.17-beta).

Cooked up by Robert & Grok Bot

## 0.3.17-beta (2026-12-08) - Catering: event costing, quote and packing checklist

New **Catering** page on the Home menu (under Recipe Book), with three tabs.

**Event**
- Customer, event name, date, address, final count due, dietary notes, bar times, service
  style (Buffet / Plated / Reception), client budget (for you only, never printed) and
  deposit paid. Over/under ±% and a Client provides / Notes box print on the quote.
- Events save as you type. **Open…** lists saved events and templates; **Save as
  Template…** keeps a reusable copy. Opening a template starts a new event with the same
  menu, numbers and charges, and blank customer, date, address, final count, budget and
  deposit.

**Cost Card**
- Top bar: Headcount, event Q-factor %, target Food cost %, Prep buffer % and the round-up
  step (default $0.50; 1000 for won).
- Lines: a recipe (Food Total ÷ portions, BEFORE the recipe's Q, so the event Q is added
  once), an inventory item (its cost per unit), or a manual line (typed name and cost).
  Each is Per guest (decimals allowed) or a Fixed quantity, and Included or Charged
  separately. Add Line, Insert Above, Edit, Remove, Up, Down.
- Price per person = (per-guest lines + fixed lines ÷ headcount) × (1 + Q) ÷ food cost %,
  always rounded UP to the step, with the markup multiplier shown next to it.
- Charged separately: suggested price = cost × (1 + Q) ÷ food cost %, rounded up; type over
  it, or 0 = Complimentary. These print as "billed on consumption" and are not in the total.
- Charges: Labor, Delivery / fuel and Rentals to start; add your own. Each is a flat amount
  or a % of the subtotal, with an optional markup % on that line (DJ $300 + 10%). No gratuity
  unless you add one.
- Totals in invoice order: cost per person (before Q), price per person, × guests,
  charges, subtotal, tax % (default 0.0), total, deposit paid, balance due.
- Prep: make = headcount × per guest × (1 + buffer), rounded up, and batches per recipe
  (make ÷ recipe portions). The buffer never changes the bill.
- **Quote PDF…**: business name and phone / email (Settings), event details, every item by
  name, one price per person ("Show per-item prices on the quote" is off by default),
  charges, items billed on consumption, subtotal / tax / total / deposit / balance, the
  over/under range and the Client provides / Notes box. Costs, Q and food cost % never print.

**Checklist**
- Several saved checklists (for example Drop-off, Full Service, Bar): pick, add, insert
  above, edit, remove and move rows; section headings are your own words.
- Print / PDF…: business header plus the event's customer, event, date and address; two
  lists side by side with Item, Qty and Packed / Loaded / Returned boxes; Packed by and
  Checked by lines with a date; a blank Notes space. Ticks are made on paper.

**Settings**
- New optional "Phone and email for catering printouts" line under the restaurant name.

**Home**
- Catering sits under Recipe Book. The Home buttons are a little shorter so all 11, the
  restaurant name and the backup reminder still fit a 1024x768 window.

Cooked up by Robert & Grok Bot

## 0.3.16.1-beta (2026-12-08) - Number entry, Category list and Insert Above fixes

Fixes and small additions after stress-testing 0.3.16-beta.

**Numbers with commas**
- On-hand count (Inventory Count) and Menu Price now follow the same comma rule as every
  other number box: thousands commas are fine (1,085 = 1085), but a decimal comma ("4,00",
  "1,5", "12,34", "1.085,50") is refused with the usual "must be a number" message. Before,
  those were quietly saved as 400, 15, 1234 and 1.0855.
- The Menu Item dialog checks the price before saving anything. A price that is not a number
  shows the error and the dialog stays open; before, it could be saved as no price.

**Batch Yield and Portions**
- A Batch Yield you type is kept as a typed yield, even when it equals the automatic sum of
  the ingredients (typing 4.00 kg when the ingredients add up to 4 kg). Before, it was
  dropped without a word and the box went back to the automatic "4". The ↺ Auto button still
  returns to automatic.
- Portions that are still automatic: typing the same number it shows (4.00 when it shows 4)
  makes it a typed portion count.

**Category**
- Fixed a crash (error box, KeyError 'popdown'): in a Recipe Book recipe, typing a Category
  and then opening its drop-down could show the generic error dialog.
- The Category and Section drop-downs close on Esc or a click outside the list, without
  changing what is chosen.
- The Category list has a blank first choice, which clears the Category. Category stays
  optional; Section always has a value.
- New Category list: **Poultry** replaces Chicken, **Bread/Pastry** replaces Bread, and
  **Pasta**, **Sauce** (right after Soup), **Sandwich** and **Breakfast/Brunch** are added.
  The open list is wide enough for "Breakfast/Brunch".
- One time, when the app opens your data file, recipes saved with Category exactly
  "Chicken" or "Bread" (any capitals, spaces around ignored) are renamed to "Poultry" or
  "Bread/Pastry". No other Category is changed, and a "Chicken" typed later is kept.

**Method**
- New **Insert Above** button next to Add Step, on the Recipe Manager and Recipe Book pages.
  It opens the step dialog and puts the new step above the selected step, or at the top when
  no step is selected. Add Step still adds at the bottom. Steps are renumbered, temperatures
  and times stay with their steps, and the PDF and print order match.

Cooked up by Robert & Grok Bot

## 0.3.16-beta (2026-12-08) - Recipe Manager tabs, Recipe Book, # column

**Recipe Manager and Cost Cards**
- The list has tabs, like Inventory's storage areas: Mains, Appetizers, Sides, Desserts,
  Beverages, Batch / Catering, Prep and Other. Search still looks at every tab (it also finds
  a Category) and jumps to the match, changing tab if it has to. Cost Cards ›, Recipes › and the
  italics for Prep / House-Made work as before.
- New **Category** column, and a click on any heading sorts the list (click again to reverse).
- On the Recipe page, Station / Portions / Batch Yield / Hold At moved up into the row with
  Show units (which stays on the right). Under them: **Category** (under Station; pick one or
  type your own: Beef, Chicken, Pork, Lamb, Seafood, Vegetable, Starch, Soup, Salad, Bread,
  Holiday, Vegetarian, Vegan) and **Section** (under Portions; Mains, Appetizers, Sides,
  Desserts, Beverages, Other). Section picks the tab. The Prep / Sub-Recipe and Batch /
  Catering boxes stay on the row below and win: ticked Prep goes to the Prep tab, ticked
  Batch / Catering to the Batch / Catering tab, and unticking returns the recipe to its
  Section's tab. The two boxes cannot both be ticked; if they ever were, Prep would win.
  A short gray note says when a box is deciding the tab. The Cost Card header is unchanged.
- A New Recipe made on a tab starts in that tab (Mains tab = Section Mains; Prep tab = Prep
  ticked).
- Older files upgrade by themselves (data file 14 to 15, after a safety snapshot when the file
  has data): every recipe gets Section Other and no Category. Nothing is moved or lost; recipes
  already ticked Prep show on the Prep tab, and Batch / Catering ones on that tab.

**Recipe Book (new, Home menu under Baker's Percentage)**
- A recipe database that is not costed and not tied to Inventory. Its own list with the same
  tabs (one per Section), Search, # and Category columns, plus New Recipe, Open and Delete.
- The recipe page is the Recipe view: name, Station, Portions (with ↺ Auto), Batch Yield,
  Hold At, Category, Section, Ingredients, Method with temperature and time, Cross-contact,
  Notes, Scale…, Print, Save PDF… and Show units. It has no Cost Card, Inventory ›, Menu ›,
  Add Uncosted Line, Prep / Batch boxes or Contains bar (put allergens in Notes).
- Every ingredient is typed: amount, unit and name (no Inventory item). They scale with
  Scale… and print in the PDF. A line with no amount ("salt to taste") prints as it is.
- Recipe Book recipes never show in Recipe Manager, Cost Cards, Menu, the Order Sheet or
  House-Made, and are never converted to costed recipes for you.

**Row numbers**
- A narrow **#** column (1, 2, 3 ...) on the left of Recipe Manager, Cost Cards, Recipe Book,
  Inventory and Menu. It is only the row's place in the list; it renumbers when you sort,
  change tab or search. It is not an ID and is never printed. On Inventory the width came
  from Vendor sells by, Price / unit and Unit Cost, not from Description.

**How to Use** describes the tabs, Category, Section, # and the Recipe Book.

**Kitchen volume on recipe lines**
- With Show units on U.S., a recipe's volume lines read in
  tsp, tbsp, cup, qt and gal (3 tsp = 1 tbsp, 16 tbsp = 1 cup, 4 cup = 1 qt, 4 qt = 1 gal)
  instead of fl oz: 12 tsp shows 4 tbsp, 48 tsp shows 1 cup, 1000 mL shows 4.23 cup. Scaled lines
  step the same way in the Scale dialog and the scaled recipe, Cost Card and Recipe Book PDFs
  (3 tsp x 4 shows 4 tbsp). Metric keeps mL / L and weight is unchanged. Display only: stored
  amounts, Inventory, purchase, the Edit Item Total line and every price per unit keep the 0.3.15
  gal / fl oz. One switch (units.KITCHEN_MIDDLE, "cup" or "fl oz") picks cups or fl oz for the middle
  range.
- **Kitchen fractions and rounding on recipe lines** (3:46 PM). Only where the kitchen
  display is used: recipe page, Recipe Book, Cost Card amount column, Scale dialog and the PDFs.
  U.S.: tsp rounds to eighths (1/8, 1/4, 3/8, 1/2, 5/8, 3/4, 7/8); tbsp to 1/4, 1/3, 1/2, 2/3, 3/4;
  cup to 1/4, 1/3, 1/2, 2/3, 3/4; oz and fl oz to 1/4 from 1 oz up and to 1/8 below 1 oz; lb, qt
  and gal to 1/4. Metric: g is whole from 10 g up and one decimal below 10 g; mL is whole; kg and
  L have up to 2 decimals. Ties round up, and a nonzero amount never shows 0 (it shows the smallest
  step). Written in ASCII, like "1 1/2 cup". Display only: stored amounts, the edit dialogs (they
  prefill the exact stored amount), costing, scaling math, Inventory, purchase, the Edit Item Total
  line, price columns and Baker's % are unchanged.

## 0.3.15-beta (2026-12-08) - Baker's % redesign, Set Main Item toggle, fixes

**Baker's Percentage**
- The step-by-step math is behind a **Show the Math** button; the Total line (for example
  Total 185.33% · dough 695 g) is always in view. The how-to is behind **How It Works**.
- 12 ingredient rows (was 8). Each Ingredient box searches your Inventory and still takes
  any typed name.
- Dough Weight Wanted and Load Example are gone. Flour Weight is now **Flour Weight (Scale)**.
- **Loaf/Rolls** and **Weight of Each**: Weight of Each = total dough ÷ Loaf/Rolls, in the
  weights' unit. Nothing changes the count behind your back when you scale the flour.
- The right-hand side is a recipe preview (formula, total dough, Loaf/Rolls × Weight of Each).
- **Export to Recipes** (top right) saves the formula into House-Made as a prep recipe with a
  linked House-Made inventory item. Every ingredient must be in Inventory; otherwise an error
  box lists the missing ones and nothing is saved.

**Cost Card**
- **Set Main Item** is a toggle: click it on the starred line and the star comes off (same
  button, no new one). Deleting the main line also clears it.
- A small gray hint beside the button: "Selects the ingredient you scale by". How to Use names
  the button in the Scale section.

**Edit Item and Inventory**
- The Total line (and the EP / drained line) shows one unit system: Metric (g, kg, mL, L) or
  U.S. (lb, oz, gal, fl oz). New in Settings: Units on recipe and cost card pages (Metric by
  default). A dish's Show units box starts at that setting. Display only.
- New items start with On Hand blank (saves as 0). Edit Item still shows the stored number.
- Purchased Pack: with the list open, typing letters jumps to the unit (cs, ea, dz, #10 cn ...).
  Closed, you can still type your own pack size.
- After Edit, the item stays highlighted and in view (Inventory, Menu, Recipe Manager and Cost
  Cards).
- Fixed: an older item (saved before 0.3.13, like Sea Salt) with a hidden vendor case in kg would
  not save when On Hand was counted in the pack (bg). The stale case size is cleared on Save.

**Printing**
- Fixed: a scaled recipe or cost card PDF showed the scale factor as Portions (Portions: 2).
  It now shows the dish's portions × the factor (50 × 2 = 100).

Cooked up by Robert & Grok Bot

## 0.3.14-beta (2026-12-03) - three-tier Bought As, drained cost, Tools menu, short units

**Inventory**
- The top bar is ‹ Home, Inventory, Recipes ›, Cost Cards ›, Menu › and a Tools ▾ menu
  (Yields, Export SDS List). It fits a 1024×768 window.
- The Status column is gone. Low rows are still red. A new Unit Cost column shows the EP
  cost of the small unit (for example $0.0040/g or $0.2500/ea). Yield % moved to the end,
  and Cost per Pour (Bar) is wider so it is not clipped.

**Edit Item: Bought As in three tiers**
- Purchased Pack / Case Ct / Unit Size / Price, for example:
  1 cs × 6 #10 cn × 2,890 g = $29.50; 1 cs × 24 btl × 355 mL; 4 blk × 160 slc;
  1 cs × 15 dz (dz = 12 ea); 1 bg × 1 × 3 kg. Case Ct and Unit Size can be left blank.
  The Price is for the whole Purchased Pack row.
- A live preview (Metric and US) shows the total, the cost of each tier (per cs, per cn,
  per dz, per ea) and the cost per kg / g / lb / oz, plus an EP line after Yield %.
- Drained weight is per inner container (one can): a #10 cn of 2,840 g with 1,750 g
  drained at $7.00 costs $4.00/kg drained. Yield % applies on top of it.
- On Hand is checked against the Bought As row: it has to be counted in a unit the row can
  read (the Purchased Pack, the Case Ct unit, or a weight / volume / count that converts).
  Save says which units work otherwise.
- The Order Sheet orders whole outer packs, for example "4 cs (6 cn × 2,890 g each)" or
  "1 blk (160 slc)". Older items (saved before 0.3.14) order exactly as before.
- Vendor is a searchable box filled with your vendors; it still takes a new name.

**Units**
- Short kitchen units everywhere: ea, cs, dz, cn, #10 cn, btl, pk, bg, jar, box, slc, ctn,
  pail, jug, blk, chb (keg, half keg and half cs are kept). New: cL (10 mL) and dz (12 ea).
- An older file has its long unit names (each, case, bottle, can ...) changed to the short
  names after a safety copy in snapshots/ (before-upgrade-<date>.db). Same amounts.
- In a unit drop-down, typing letters jumps to the first match.

**Everywhere**
- Right-click any text box for Cut / Copy / Paste / Select All.
- Numbers can be typed with commas (2,890 or 1,500).
- Menu: right-click a row for Edit, Delete and Enter Sales….
- Add / Edit Menu Item: Main Recipe / Item comes first and fills in the Menu Name (you can
  still type your own name).
- Recipe Manager: prep and House-Made recipes are in italics, with the legend
  "Italics = Prep / House-Made".
- Serving Size is greyed out on a single-portion plated dish (it opens for a prep, a batch
  or a dish with more than one portion).
- A little more room before Set Main Item and before Hold At.
- Costs recalculate about 200 ms after you stop typing, without leaving the box.
- How to Use covers all of the above.

**File format**
- The file moves to version 14: items gain Case Ct (case_count, case_unit). Both start empty,
  so every existing item, recipe, cost and sale stays exactly as it was. A safety copy is saved
  in snapshots/ before the upgrade, and it all runs in one transaction.
- Fixed: a file with a pack label like "750 mL bottle" made a new safety copy on every open.

Cooked up by Robert & Grok Bot

## 0.3.13-beta (2026-12-02) - whole packs, Search, striped tables, quick hops, synced Menu Price

**Edit Item and the Order Sheet**
- The Vendor Only Sells Full Packs tick box is gone. A pack is always a whole pack: the
  Order Sheet orders whole packs, the way the Bought as row says. For one thing from the
  store, type 1 each, or 1 bottle of 500 mL.
- Fixed: a Bought as of 1 case of 12 kg (or 1 box of 5 lb, 1 case of 6 #10 can) could
  not be saved ("The vendor case size (case) has to convert to this item's unit (kg).
  Pick a matching unit.") and could break the Order Sheet. All of them save and order
  cleanly now. Items with a pack size order whole packs when they run low
  (for example "2 cases (12 kg each)").
- #10 can is a new unit in every unit list (Bought as, On Hand, Purchase, recipe lines).
  It counts as one each, and works with Label Net Weight and Drained Weight.
- Nothing changes in the file format. Older items that had a typed Vendor sells by size keep
  it, and keep ordering by that size.

**Recipe Manager**
- A Search box sits above the list. Type a name and the blue highlight jumps to the first
  match (a name that starts with the text comes first; any letter case). The list is not
  filtered. Press Enter in the box, or double-click a row, to open it. Clearing the box
  puts the highlight back on the top row.

**All the tables**
- A very light grey stripe (#F4F5F7) on every other row in Inventory, Count, Order Sheet,
  Recipe Manager, Cost Cards, the ingredient and step tables, Yields and the Menu. Red LOW
  rows, gold allergen text and the Menu's Star / Plowhorse / Puzzle / Dog colours still win
  over the stripe. Baker's Percentage, Settings & Backup and How to Use are unchanged.

**Quick hops**
- Inventory, Recipe Manager, Cost Cards and the Menu each have the same hop buttons, so you
  can go straight to Inventory, Recipes (or Cost Cards) and Menu without returning Home.
  The Cost Card and Recipe screen gets Menu › next to Inventory ›. The "Each dish is one
  record" line moved down beside Search so no header is clipped at 1024×768. The Menu's
  Sales period line sits on the right of the tab row, so it is not clipped by Cost Cards ›.

**Menu Price**
- A Menu item made from a recipe, with no included sides, shares that recipe's Menu Price:
  editing it in Edit Menu Item updates the Cost Card, and editing Menu Price ($) on the Cost
  Card updates every such Menu item. A Menu item with included sides keeps its own Menu
  Price, and Edit Menu Item says so under the price.

## 0.3.12-beta (2026-12-02) - Menu, Batch / Catering, sales and BCG classes

**Home**
- A Menu button sits right under Cost Cards. All nine home buttons, the name and the
  backup reminder fit a 1024×768 window.

**Cost Card and Recipe**
- Two mutually exclusive ticks sit on both views, on the row under Station / Portions /
  Batch Yield / Hold At (or Q-Factor / COGS / Menu Price / Batch Yield): Prep / Sub-Recipe
  (Not Sold Directly) and Batch / Catering (Tray / Pan). Checking one clears the other.
- On the Recipe Manager list, Cost Cards › sits next to Inventory › and opens the Cost
  Cards list; on Cost Cards the same button says Recipes ›. The helper line is shorter so
  it is not clipped on a 1024-wide window.
- The Unit Cost column is a little wider, so a cost like $0.3125/each is not clipped.

**Menu**
- A new Menu page (Home > Menu) lists what you sell: Mains, Appetizers, Sides, Desserts,
  Beverages, and Batch / Catering. Jump to Recipes or Inventory from the top bar, or press
  Enter Sales… to type units sold for a period (Dec 2026).
- Each a-la-carte row shows Description, Allergens, EP Cost (the live portion cost from
  the linked recipe, or the unit cost of a bottled or canned inventory item, plus Included
  Sides / Add-ons), Menu Price, Food Cost %, Margin, Units Sold and Class. Batch / Catering
  shows Portions, Batch Cost (Total After Q-Factor plus sides), Selling Price, Cost % and
  Gross Profit.
- Add / Edit Menu Item: Menu Name, Menu Section, Main Recipe / Item (non-prep Cost Cards,
  with [Batch] on a batch recipe; inventory items too), Included Sides / Add-ons, allergens
  rolled up automatically plus optional extras, and Menu Price (Selling Price on a batch
  item). A live cost and margin line sits above Save. Picking a batch recipe while adding
  selects the Batch / Catering section; picking a recipe fills a blank name and a blank
  price from the Cost Card.
- Enter Sales… stores units sold for the period you name. Classes (Star, Plowhorse,
  Puzzle, Dog) are worked out independently in each a-la-carte tab: high popularity is
  70% of the average units sold in that tab, when there are at least two items and some
  sales; average margin is weighted by units sold among priced items that have sales.
  A missing price or zero sales never crashes the page; Class stays blank until there is
  enough to classify.

**How to Use BrigadeOS**
- The in-app page and this file describe the Menu, Included Sides, the Batch / Catering
  tick, Enter Sales and the 70% BCG classes, and the Cost Cards › / Recipes › list toggle.

**Data file**
- Data file layout 13: recipes.is_batch, menu items, included sides, and sales periods.
  A safety copy is saved first in ~/BrigadeOS/snapshots (before-upgrade-<date>.db) when
  the file has data. Existing dishes stay a-la-carte (the batch flag starts off). Item
  costs, portion counts and the Order Sheet do not change when an older file is opened.


## 0.3.11-beta (2026-12-02) - Simpler Edit Item, inventory totals, Cost Card polish

**Edit Item**
- One Bought as row replaces Pack Count, Pack Size, Purchase Weight or Volume, Price and
  Vendor Sells By: "12 bottle of 250 mL for $36.00". Pack count starts at 1, so a single
  bag is "1 bag of 25 kg for $21.50".
- The stored purchase amount is still the total the price buys (12 × 250 mL = 3,000 mL).
  Opening an older item divides that total by the pack count, so the unit cost does not
  change. Typing your own size still works.
- A live cost line sits above Save: "Total: 3,000 mL · $3.00/bottle · $12.00/L ($0.0120/mL)".
  A tiny per-gram or per-mL cost never shows as $0.00/g.
- Yield %, Label Net Weight and Drained Weight sit in a drawer, closed by default, and open
  on their own when an item already has one of them set.
- A linked House-Made item shows the live recipe cost in the locked Cost Per box
  ($6.80 / kg (from recipe)).
- "Vendor only sells full packs" keeps the Order Sheet ordering whole packs. The old Vendor
  Sells By box is gone from the form; a size already typed is kept.

**Inventory**
- A dollar total on the bottom bar shows this tab and All Inventory, and updates as you
  add, edit or delete items or switch tabs. Items that cannot be valued are skipped.
- Vendor Sells By no longer repeats "case case". Price per Unit shows per kg or per L when
  a per-gram or per-mL price would read as $0.00.
- A Recipes › button next to Export SDS List opens Recipe Manager. The "Check the vendor
  label for allergens." reminder sits on the tab row above Price / Cost and Price per Unit,
  so the top bar stays clear on a 1024-wide window.

**Cost Card and Recipe**
- The dish name box is wider. The back button says ‹ Recipes on both views. Recipe Manager
  has an Inventory › button next to the title, and the Cost Card and Recipe views have one
  next to the Recipe button, so you can jump to Inventory to fix an ingredient price. The
  top bar still fits a 1024-wide window, including names like "Okonomiyaki Sauce".
- Portions can be worked out automatically (batch yield ÷ serving size) when both are a
  weight or both are a volume, with ↺ Auto to return to that after typing your own count,
  the same idea as Batch Yield. Existing dishes keep the portions already typed.
- A Prep / sub-recipe tick hides Menu Price, COGS %, Suggested Selling Price and Gross
  Profit, and highlights Batch Cost and Cost per Yield Unit. Cost per Yield Unit also
  shows on a regular dish when a batch yield is set.
- Unit Qty and Unit Size are one Amount column (70 g, 115 mL). Batch Yield is one compact
  row. The House-Made cost badge sits at the top of the summary.

**How to Use BrigadeOS**
- The in-app How to Use page walks through the new Edit Item box (Bought as, the live
  cost line, Vendor Only Sells Full Packs, the Yield / Label Net / Drained Weight drawer,
  and linked House-Made cost), Inventory dollar totals, Recipes › and Inventory ›
  quick-hop buttons, automatic portions and Prep / Sub-Recipe. A picture of the Edit
  Item box (Oyster Sauce bought as 12 bottle of 250 mL for $36.00) sits under that
  walkthrough. It also says that deleting inventory items does not delete your recipes.

**Data file**
- Data file layout 12: portions automatic vs typed, and the prep flag. A safety copy is
  saved first in ~/BrigadeOS/snapshots (before-upgrade-<date>.db). Item costs and recipe
  costs do not change when an older file is opened.

## 0.3.10-beta (2026-12-01) - Print and Save PDF fix

**Printing**
- Print and Save PDF work again on a dish that has a Serving size but no saved serving
  unit. Before, the whole page stopped with "Sorry, BrigadeOS could not finish that" (or
  "could not write that PDF"). This was an old problem, not the new allergens.
- Such a serving size now prints as just the number. Fill in the unit and it prints as
  before, like 120 g.
- Typing a Serving size now also saves the unit shown next to it ("g" unless you pick
  another), so it is never left blank.
- An ingredient line with an unknown unit from an old file now shows under "Not costed" on
  the Cost Card instead of stopping the printout.
- 10 new tests (461 in all).

## 0.3.9-beta (2026-12-01) - Allergens, one Pack Size list, new menu order, CAD / AUD / NZD

The developer's 0.3.9 list.

**Pack Size**
- Pack Size now uses the same unit list as On Hand, Purchase Weight or Volume and Vendor
  Sells By: g, kg, oz, lb, mL, L, fl oz, qt, gal, each, dozen, can, bottle, case, half
  case, keg, half keg, bag, box, pack. The long list of set sizes (Case of 355 mL cans,
  keg sizes and so on) is gone. You can still type your own, like 750 mL bottle.
- A plain line in Add Item and Edit Item says what the two boxes mean: Pack Count = how
  many units come in what you buy. Pack Size = what each unit is. The size or amount goes
  in Purchase Weight or Volume.
- Example: a case of 24 cans of 355 mL is Pack Count 24, Pack Size can, Purchase Weight or
  Volume 8,520 mL (or 1 case).

**Home menu**
- New order: Inventory, Recipe Manager, Cost Cards, Inventory Count, Order Sheet, Baker's
  Percentage, Settings & Backup, How to Use BrigadeOS. Cost Cards sits right under Recipe
  Manager. How to Use lists the same order.

**Taskbar icon**
- The toque is crisper at 24, 32 and 48 px: a thicker outline (2 px, 3 px at 48), solid
  black pleats and straight edges on whole pixels, so it no longer looks soft in the Linux
  Mint taskbar.

**Allergens**
- Edit Item has one Allergens box right under Description, for every item. Type your own,
  comma-separated (Milk, Wheat), or tick the U.S. Big 9 from the Big 9 list: Milk, Eggs,
  Fish, Shellfish, Tree Nuts, Peanuts, Wheat, Soy, Sesame.
- Inventory has a short Allergens column.
- Recipes and Cost Cards show a highlighted Contains: line (coloured like LOW) right under
  Ingredients. It is worked out from every ingredient's Allergens box, House-Made items
  included. Printed recipes and cost cards have it too. The Recipe Manager list has an
  Allergens column.
- Cross-contact note: an optional line on each dish (shared fryer, shared grill). It shows
  above Step 1 in Method and prints with the recipe and the cost card.
- The old House-Made "Contains an Allergen" tick box is replaced by the Allergens box. An
  item that had it ticked shows "Allergen (not named yet)" until you type the real names.

**Method**
- Method rows are tighter, with no extra gap between steps.

**Currency**
- Settings adds CAD, AUD and NZD. All three use $ with two decimals, like USD. The list
  shows the sign and the code ($ USD, $ CAD, $ AUD, $ NZD) so the dollars are easy to tell
  apart. Older files read as USD.

**Data file**
- Data file layout 11: item allergens and the cross-contact note. A safety copy is saved
  first in ~/BrigadeOS/snapshots (before-upgrade-<date>.db).
- 28 new tests (451 in all).

## 0.3.8-beta (2026-11-29) - Right-click menus, one unit list, weight and volume from the label

The developer's 0.3.8 list.

**Right-click menus on every list**
- Right-click the ingredients, the method, any Inventory tab, Cost Cards, Recipe Manager,
  Inventory Count, the Order Sheet or Yields: Edit and Delete (Delete always asks first).
- Where the order matters (ingredients and method steps) there is also Insert Above,
  Insert Below, Move Up and Move Down. Insert Above opens Add Ingredient and puts the new
  line right there.
- Every menu closes when you click anywhere else, press Esc, or switch to another window.
  The Method menu used to stay open until you picked something.
- The Menu key or Shift+F10 opens the menu from the keyboard.
- Menus use the app's own font size, so they are easy to read.

**Recipe page**
- The extra "+ Add Step" at the top right is gone. Add Step is at the bottom, with Edit,
  Remove, Up and Down, and on the right-click menu.
- Buttons are never cut short ("Add Uncosted Lin"). They grow to fit their words, also with
  the wider fonts a Linux Mint desktop uses. Scale..., Print and Save PDF... always keep
  their full names.
- The Pack Size list scrolls, so it never runs off the top of the screen.

**One standard unit list**
- On Hand, Purchase Weight or Volume and Vendor Sells By all use the same list, in every
  storage area: g, kg, oz, lb, mL, L, fl oz, qt, gal, each, dozen, can, bottle, case, half
  case, keg, half keg, bag, box, pack.
- Recipe lines still have tsp, tbsp, cup and pt as well.
- A case is your Pack Count (how many in it). A half case is half of that. Nothing assumes
  24.
- You can buy by a count now: 1 case of 24 cans at $12.00 is $0.50 a can.
- Older files: "btl" is changed to "bottle" when the file is opened. A safety copy is saved
  first in ~/BrigadeOS/snapshots (before-upgrade-<date>.db).

**Pack size only suggests**
- New presets: cans (12 fl oz, 16 fl oz, 355 mL, 500 mL, 15 oz, 28 oz) and cases (Case of
  12 fl oz cans, Case of 750 mL bottles, Case of 1 L bottles ...). Typing your own still
  works.
- Picking one only suggests Purchase Weight or Volume. The amount and the unit stay free to
  change, and the unit list is never cut down. (It used to get stuck on lb.)
- A case preset uses the Pack Count: 12 x 750 mL = 9,000 mL. Change the Pack Count and the
  amount follows, until you type your own.

**Weight and volume from the label**
- "Can net weight" is now **Label Net Weight** and works for any item: a bottle of beer,
  oyster sauce, ketchup, BBQ sauce.
- With a volume as well (1 L, or a Pack Size like 1 L bottle), the item can go in a recipe
  as g OR mL, and both cost right. Example: beer bought as 1 L for $5.00, label 1,150 g:
  $5.00 ÷ 1,150 g = $0.0043 a gram, so 462 g of beer is $2.01.
- The Add Ingredient box shows the label math: "From the label: 1.15 kg in 1 L (1.15 g per
  mL)".
- Without both numbers there is no guessing (never 1 g = 1 mL). A plain message says to add
  the Label Net Weight.
- Scaling and the automatic batch yield use the label too.

**Smaller fixes**
- Baker's Percentage: a typo now clears the old % answers instead of leaving them next to
  the error. Fix the typo and they come back.
- Inventory, Chemical tab: the SDS column says just "Link", or stays blank.
- SDS List PDF: the links are clickable (blue and underlined). They open in your browser.

**Data file**
- Data file layout 10 (unit names). Nothing else changes.
- 34 new tests (423 in all).

## 0.3.7-beta (2026-11-29) - Korean won, weights-first baker's %, SDS List

The developer's 0.3.7 list: fixes from testing 0.3.6 on his own computer, plus Korean won.

**Korean won (₩)**
- Settings > Currency now offers ₩ (Korean won) next to $, £ and €. US dollars
  stay the default. The name shows next to the sign, with an example.
- Won shows in whole won with commas and no decimals: ₩1,395, ₩9,575, ₩10,000.
- It always rounds UP to the next whole won, so a plate is never under-costed:
  ₩1,394.2 shows as ₩1,395.
- Only the display rounds. The exact number is kept, so a pinch of salt still
  adds its real cost to the dish.
- Used everywhere money shows: price boxes, Inventory, cost cards, cost per pour
  and per beer, and the PDFs.
- In won, a cost per gram or per mL shows per kg or per L instead (₩8,900/kg,
  not ₩9/g), so the line adds up: 600 g of kimchi at ₩8,900/kg is ₩5,340.

**Baker's Percentage: type the weights, get the %**
- The % works out as you type each weight. No button to press.
- Example: Flour 600 g, Beer 462 g, Salt 12 g, Yeast 4 g gives 100%, 77%, 2%
  and 0.67%. Total 179.67%. Every step of the math is shown.
- The flour line is the one with "flour" in its name, or the first line. A note
  says which one it used, and its % box turns light yellow.
- The Flour box on each line is now labelled "Flour". Tick it to pick the flour
  yourself, or tick more than one for two flours.
- A typo (like 1o instead of 10) gets a plain message, not a crash.
- % to weights still works: type the %s, a flour or dough weight, and press
  Work Out Weights.

**Arrow keys on every page**
- Left and Right move the cursor in the text as usual. At the start or end of
  the text they jump to the box before or after.
- On the Baker's page, Up and Down stay in the same column, like a spreadsheet.

**Bar and chemical items**
- Picking a pack size from the list (1 L bottle, 750 mL bottle, Half keg ...)
  fills Purchase Weight or Volume every time. A size you type yourself does not
  change it.
- The Purchase Weight or Volume unit box lists only weights and volumes. A count
  like btl or keg goes in On hand, and the message says so.
- Chemical and Bar items start in L instead of kg.

**SDS: just the web link, and one list to print**
- The Attach File and Open / Print buttons are gone. Paste the SDS web link
  from the maker or the vendor. No file picker to fight with, and no sds folder
  to back up.
- New **Export SDS List** button on the Inventory screen. It makes one PDF table
  of every chemical with its Item, Vendor, Storage Area and SDS Link. Print it
  for the SDS binder or hang it by the chemical shelf. A chemical with no link
  says "None yet: ask the vendor".
- A sheet attached in 0.3.6 still shows as its file name (sds/...). Nothing
  breaks.

**Title Case on buttons**
- Every button, menu item and window title is in Title Case: Add Ingredient,
  Add Uncosted Line, Add Step, Add Item, Back Up Now, Set Main Item, New Recipe,
  How to Use BrigadeOS ...
- A test reads the screen code and opens every screen to keep it that way.

**Sharper taskbar icon**
- The 16, 24, 32 and 48 px icons are drawn pixel by pixel instead of shrinking
  the big one, so the toque is sharp, not fuzzy. Every size goes to the window
  manager, so the Linux Mint taskbar picks the one that fits.

**Smaller fixes**
- Milliliters are written mL everywhere. Typing ml still works.
- Inventory on a narrow (1024 px) screen: the Bar tab's columns no longer get
  cut off. A side-to-side scroll bar shows the rest.

**Data file**
- Data file layout 9. A file from 0.3.6 or older that has "ml" in it is changed
  to "mL" when opened. A safety copy is saved first in ~/BrigadeOS/snapshots
  (before-upgrade-<date>.db). Nothing else changes.
- 37 new tests (389 in all).

## 0.3.6-beta (2026-11-29) - Yields page, baker's percentage, bar pours and SDS

The developer's 0.3.6 list: cleaner headers, a yields reference, a baker's calculator,
and the bar and chemical items he asked for.

**Title Case, headers that fit**
- Every label and column header is in Title Case (Main Item, Unit Cost, Price
  per Unit, Vendor Sells By...). Short hints in brackets stay as written.
- Every list column is at least as wide as its header, so no header is cut off
  ("Main item" used to be).

**Cost Card**
- New Yield % column: the item's own Yield % from Inventory (a blank Yield %
  shows 100, House-Made items show —). On screen and on the PDF.
- Unit Cost is the EP cost, and the card now says so: the AP price ÷ the Yield
  %. Example: $10.00/kg at 80% = $12.50/kg. (The math was already EP; tests
  check it.)

**Inventory > Yields (new)**
- A reference list in three tabs: Meats & Seafood (NAMP cuts, chicken, and a few
  common restaurant fish), Fruits & Vegetables, and Pastas & Grains. 130 rows to
  start with.
- Trim Yield % (AP to EP) is never over 100%. Cooked Yield % (dry rice, pasta,
  beans to cooked weight) can be over 100% and has its own column, so it never
  ends up in an item's Yield % by mistake.
- Every number can be changed; add your own items in any category; delete
  rows. The starting list is added once and never put back over your changes.
- Added items sit alphabetically in their category, and stay sorted after you
  rename one.
- Source is a drop-down of common names (Chef's list, USDA AH-102 (1975),
  USDA AH-102, My kitchen) that also takes anything you type, for example
  "My trim test". It is on the page and on the PDF.
- Where a USDA figure is used it is cited: USDA Agriculture Handbook No. 102
  (Matthews & Garrison, 1975, public domain).
- Print and Save PDF work like a recipe.

**Baker's Percentage (new, on the home menu)**
- Weights to % (flour = 100%), or % to weights for a flour weight or a dough
  weight you want. More than one flour is fine (tick Flour on each).
- Every step of the math is shown in plain words, with a short how-to and a
  worked example (1,000 g flour, 650 g water, 20 g salt, 10 g yeast = 168%;
  5 kg of dough needs 2,976.2 g flour). It never changes a saved recipe.

**Bar and chemical items**
- Buy by volume: Purchase Weight or Volume now takes L, ml, gal, fl oz (and the
  other volumes) as well as weights.
- New count units: btl, keg and half keg (each is one container).
- Pack size is a drop-down of common sizes (750 ml bottle, Half keg (15.5 gal),
  50 L keg, #10 can, 50 lb bag ...) and still takes anything you type. A size
  with an amount fills Purchase Weight or Volume when that box is empty
  (12 x 750 ml = 9,000 ml for a case of 12).
- Bar cost per pour, and per beer from a keg: type the pour size on a Bar item.
  The form and the Bar tab show the cost of one pour and how many pours you get.
  A Yield % under 100 (foam, line loss) gives fewer, dearer pours.
- SDS on Chemical items: paste a web link or attach the PDF (it is copied into
  ~/BrigadeOS/sds). Open / Print shows it. The Chemical tab has an SDS column.

**Look**
- App icon is the tall white toque on a medium-blue rounded square,
  redrawn as a clean vector (not a cropped photo) and rendered at 16 to 512
  pixels, plus a Windows .ico. At 16 and 32 pixels the pleats are fewer and
  thicker so the hat stays readable. The Linux menu launcher uses it.
- Settings & Backup: "Cooked up by Robert & Grok Bot" in small grey italics,
  lower right, under "All changes save as you make them."

**Data file**
- Data file layout 8: items gain pour size and SDS; a new yields table. Older
  files upgrade by themselves when opened; nothing is lost.
- Note: a backup is still the one data file. Attached SDS PDFs live in the sds
  folder next to it; copy that folder too when you move computers.

**Tests**
- New `tests/test_036.py` covers each piece above. Older tests were updated for
  the Title Case wording, the new Yield % column, the new units and the new
  home menu button. Follow-up tests cover a custom Yields source, alphabetical
  order after add and edit, and the redrawn toque icon.

## 0.3.5-beta (2026-11-27) - arrows between boxes, and start on Windows, Mac and Linux

Fixes from the developer's test of 0.3.4-beta, plus a straightforward start for testers
on Windows and Mac.

**Up and Down move between boxes**
- In a form or popup (Add/Edit item, Add ingredient, Scale, Settings, and the
  others), Up and Down move to the previous or next box, like Tab and Shift+Tab.
- A closed drop-down no longer changes its value when you press Up or Down (a
  unit could jump by accident, for example yeast purchase weight becoming cup).
  Click the drop-down, or press Alt+Down or F4, to open the list; then Up, Down
  and Enter pick.
- Multi-line notes and method boxes still use Up and Down to move between lines.
  Type-to-search still uses Down to open and move in its list. Lists (including
  Inventory Count while you type in the On hand box) still use Up and Down to
  move the row.

**Start on Windows, Mac and Linux**
- Windows: double-click `run_brigadeos.bat`. It finds `py` or `python`. If
  Python is missing, a short message points to https://www.python.org/downloads/
  and reminds you to tick **Add python.exe to PATH** (and leave tcl/tk ticked).
- Mac: double-click `run_brigadeos.command` (the executable bit is kept in the
  zip). If Python is missing, a short message explains how to install it.
- Linux: `run_brigadeos.sh` is unchanged in use (it also explains how to install
  Python if it is missing).
- Your kitchen data still lives in a BrigadeOS folder in your home folder
  (`C:\Users\<you>\BrigadeOS` on Windows, and the matching home folder on Mac
  and Linux). PDF and file boxes work on all three.
- `INSTALL.md` and a README section, "Getting started on Windows, Mac, Linux",
  walk through this in plain words.

**How to use, docs, tests**
- The tutorial has a short "Moving around" note on the keys. README and this
  file updated.
- New tests cover field-to-field arrows with real keypresses under a window
  manager, the launchers, the data folder path, and a check that the zip ships
  no kitchen data file and no error log.


## 0.3.4-beta (2026-11-27) - type-to-search and arrow keys in popups

Fixes from the developer's test of 0.3.3-beta on Ubuntu.

**Type to find an item**
- In Add ingredient, and when you link a House-Made item to a recipe, you can
  type to search the list. t or T shows items starting with T (it is not
  case-sensitive). Items that start with what you typed come first, then names
  that contain those letters. Type more letters to narrow the list (tom). Esc
  clears. Down and Enter pick from the list. Saving a name that is not in the
  inventory is refused, with a plain message.

**Arrow keys in popups**
- The first box in a popup is focused when it opens, so Up and Down reach the
  drop-down (they were going to the list behind the popup on a real desktop).
- The open drop-down list, which is a separate window, now has its own Up/Down
  and Enter bindings. This is checked with real keypresses (xdotool) under a
  window manager, for Add ingredient and for Inventory Add/Edit item (Storage
  area, On hand, Purchase weight, can weights, and Vendor sells by).

**How to use, docs, tests**
- The tutorial has a short "Type to find an item" note. README and this file
  updated.
- 10 new tests (292 in all), including real keypresses under a window manager.



## 0.3.3-beta (2026-11-27) - tester fixes, round 3

Fixes from the developer's test of 0.3.2-beta.

**Scale dish (crash and batch yield)**
- Saving a scaled recipe or cost card PDF no longer trips over the Scale box's
  modal grab (that was the likely cause of the generic "BrigadeOS could not finish
  that" box after the preview filled). The file box is parented to the Scale box
  and the grab is released while it is open.
- The scaled batch yield is the dish's yield multiplied by the exact factor
  (1,085 g of ciabatta scaled 600 g → 1,000 g is 1,808 g, not 1,250 g). The base
  recipe is never changed: Save PDF prints a copy for the binder.
- Amounts such as 1,085 are accepted (thousands separators) and entry boxes no
  longer insert commas, so a re-save cannot reject a shown yield.

**Uncosted lines on the Cost Card**
- Lines such as Water now show on the Cost Card (and the cost-card PDF) with the
  amount and unit, $0.00, and the note "covered by Q-factor". They are not added
  to the food total.

**Batch yield, automatic**
- The default batch yield is the sum of every ingredient amount (costed or
  uncosted) that converts to the yield unit: weight with weight, volume with
  volume. You can type a different number (for example after baking loss). The
  box says "automatic" or "typed", and Back to automatic restores the sum. Same
  on the Cost Card and the Recipe. Existing dishes that already had a typed yield
  keep it; new or blank yields use the automatic sum.

**One unit list, everywhere**
- Every unit drop-down uses the full master list from Inventory > Add/Edit item >
  On hand: g, kg, oz, lb, ml, L, tsp, tbsp, cup, fl oz, pt, qt, gal, each, dozen,
  case, can. That includes Vendor sells by and Add ingredient (which now offers
  each). A unit that cannot convert for costing can still be chosen; on Save a
  plain message explains what is needed. Costing math is unchanged.

**Arrow keys in popups**
- Up and Down work in drop-downs while a popup (Add/Edit item, and the other
  boxes) is open. Tab moves, Enter saves (except in a multi-line text box), and
  Escape closes. Opening a drop-down no longer hits a KeyError on the list
  window (that also showed the generic "could not finish that" box).

**House-Made from a dish**
- Make House-Made item on a dish such as Ciabatta uses the automatic batch yield
  if needed, will not create a second item for the same dish, and needs a weight
  or a volume so the cost per kg or per L can be worked out. The How to use page
  explains using the bread as a House-Made ingredient in a sandwich.

**How to use, data, tests**
- The tutorial says scaling prints a binder copy and never changes the base
  recipe, that batch yield is automatic, and how to use house-made bread in a
  sandwich.
- Files from 0.3.2 and earlier are upgraded when opened (schema 7: a flag for
  typed vs automatic yield). Existing typed yields are kept.
- 21 new tests (282 in all) for the ciabatta scale case and the rest of this round.



## 0.3.2-beta (2026-11-27) - tester fixes, round 2

Fixes from the developer's test of 0.3.1-beta.

**Price boxes**
- The Price box (and House-Made Cost per, and the Cost Card Menu price box) shows the
  currency sign from Settings next to it, and shows two decimals: 45 becomes 45.00. A price
  with more decimals (a cost of 0.0044 a gram) keeps them, so saving never changes a number.

**One master unit list**
- Every unit box draws from one list: g, kg, oz, lb, ml, L, tsp, tbsp, cup, fl oz, pt, qt,
  gal, each, dozen, case, can. New volumes: tsp, tbsp, cup, pt (exact U.S. sizes).
- On hand now offers kg and g (and the whole list except `can`). Vendor sells by shows the
  units of the same kind as the item's unit. Purchase weight and the can net / drained
  weights stay weight only (g, kg, oz, lb), in the same order. Add ingredient shows the units
  that fit the item; `can` appears only for a counted item with a can weight.
- Add uncosted line now has an Amount and a Unit (whole list) and shows e.g. `750 ml Water`.
  Uncosted lines with an amount scale with the dish; they are never costed.
- Unit lists open tall enough to show every unit.
- Costing is unchanged and tested (cup, tbsp, tsp, pt costed from L, gal and so on).

**Arrow keys**
- Up/Down move through the lists on Inventory, Cost Cards, Recipe Manager, ingredients,
  method steps, Inventory Count, Order Sheet and the home menu. Lists are ready to use as soon
  as a screen opens. On Inventory Count Up/Down work even while the cursor is in the On hand
  box (that was why they seemed dead there). Enter opens/edits the selected row.
- In drop-down boxes Up/Down change the choice one step; Alt+Down or F4 opens the list,
  where Up/Down/Enter pick.

**Wording**
- Recipe Manager: button "New recipe", popup "New recipe" with "Recipe name". Cost Cards say
  "New dish" / "Dish name". The list heading and the back button follow the view.
- Batch yield unit box uses the master list (g, kg, oz, lb, ml ... gal) on both views.

**Scale dish (rebuilt)**
- "By total batch" is gone. Scaling is by the main item only. With no main item set, pick it
  in the box from the dish's ingredients (it is remembered when you save a PDF).
- The unit box next to New amount is filled with the units that fit the main item.
- A preview in the box lists every line, saved amount and scaled amount, each in its own unit.
- Works for U.S. and metric and across them (2 lb to 5 kg = factor 5.51). Counted items scale
  by the factor. Weight to volume gives a plain message (no density).
- Blank or bad input shows a message that names the New amount box. The old
  "could not convert string to float" box is gone.
- Scaled printouts round amounts sensibly (whole numbers from 100 up, one decimal from 10 up).

**Plain messages everywhere**
- Dish number boxes (Portions, COGS %, Menu price, Batch yield ...), ingredient and uncosted
  amounts, On hand counts, and backup/PDF problems now say what is wrong in plain words.
  Anything unexpected shows "BrigadeOS could not finish that. Your saved data is safe" and
  writes the technical details to `error-log.txt` next to the data file.

**Your data**
- Files from 0.3.1 and earlier are upgraded when opened. The old items table locked the unit
  list, so it is rebuilt without the lock (every item, id and link kept), inside one
  all-or-nothing step, after a safety copy is saved to `snapshots/before-upgrade-<date>.db`.
  Restoring an older backup upgrades it the same way.

**Docs and tests**
- How to use BrigadeOS has new Units and Scaling sections. README and this file updated.
- 80 new tests (262 in all).

## 0.3.1-beta (2026-11-27) - tester fixes

Fixes from the developer's test of 0.3.0-beta on his own Ubuntu PC.

**Method steps**
- Cancel in the Add / Edit step box now always just closes it. It no longer checks the text,
  so it can no longer say "Type the step." Esc and the window's close button do the same.
- The Add step button can no longer be pushed off the bottom of the window. The button rows
  are laid out first, the lists shrink and scroll, and "+ Add step" is also in the Method
  header. The window now starts at a size that fits a 1024x768 screen. Checked at 1024x768
  and at a smaller window, on both the Cost Card and the Recipe view.
- Double-click a step to edit it (double-clicking empty space does nothing).
- Right-click a step: Edit, Delete, Insert step above, Insert step below, Move up, Move down.
- Steps with long text no longer make the screen slow to redraw.

**Ingredient amount units**
- A counted item (unit case with a pack count, or each) that has a can net or drained weight
  now also offers `can` (one pack unit, the same as each) and g, kg, oz and lb in Add
  ingredient. Weights are costed from the can's drained weight, or the net weight when no
  drained weight is entered; a note on the box says which. Example: a case of 6 #10 cans at
  $45.00 is $7.50 a can; with a 2 lb drained weight that is $3.75 per lb. Yield % still applies.

**Add item box**
- Pack count stays a plain number (hint: number of units in the case, e.g. 6).
- Can net weight and Can drained weight each have a unit box (g, kg, oz, lb). The unit is
  stored with the weight. The drained weight cannot be more than the net weight.
- The par's unit is shown next to the Par box.
- Pack size is a label only (hint: label only, e.g. #10 can). Yield % hint: type 80 for 80%.
- Number boxes give friendly errors that name the box and give an example.
- Existing 0.3.0 data opens fine. A can weight saved without a unit has to be given one
  the next time that item is saved; nothing is guessed.

**Home menu and Settings**
- Home menu order: Inventory, Cost Cards, Recipe Manager, Inventory Count, Order Sheet,
  Settings & Backup, How to use BrigadeOS.
- Currency can now be changed in Settings, with a confirmation that existing prices are NOT
  converted and must be re-entered. The "locked" wording is gone, including first-run setup.
- Order Sheet quantities read "1 case" / "2 cases". When nothing is below par, the Order Sheet
  now explains why (an item shows only when it has a par and on hand is below it).

**How to use BrigadeOS**
- New tutorial page on the home menu, in plain kitchen language: setup order, what each screen
  does, the par / below-par / yield rules, and a worked green beans example with a picture of
  the filled-in Add item box (bundled with the app, works offline).

**Under the hood**
- Data file layout version 5 (adds the two can weight unit columns). Older files and backups
  are upgraded automatically.
- 68 new tests (183 in all).

## 0.3.0-beta
First full beta: Inventory, Recipe Manager, Cost Cards, Inventory Count, Order Sheet,
Settings & Backup.
