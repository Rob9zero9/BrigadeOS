# BrigadeOS 0.3.0-beta

A free, offline desktop app for working chefs: inventory, recipes, cost cards,
counts, order sheets, and backups. Licensed under the GNU General Public License
v3.0 or later (see `LICENSE`). Nothing is sent anywhere: no cloud, no network.

This is the v0.3 beta. The plan it follows is `docs/BrigadeOS_Spec_v0.3.docx`.

## Install on Ubuntu 24.04

You only need step 1 once on this computer. You do not need to be a programmer.

### 1. Install the window toolkit (once)

Ubuntu already has Python. BrigadeOS also needs the toolkit that draws its
windows.

1. Open the **Terminal** app (search for “Terminal” in the Ubuntu menu).
2. Type these two lines, pressing Enter after each. It will ask for your
   computer password; that is normal, and nothing is typed on screen as you
   enter it:

       sudo apt update
       sudo apt install python3-tk

3. If it asks “Do you want to continue?”, type `Y` and press Enter.
4. You can close Terminal when it finishes.

### 2. Unzip BrigadeOS

1. In the **Files** app, go to the folder where you downloaded
   `BrigadeOS-0.3.0-beta.zip` (often Downloads).
2. Right-click the zip file and choose **Extract Here**.
3. Open the new folder, named `BrigadeOS-0.3.0-beta`. Leave this folder where
   you can find it; the app runs from it.

### 3. Start the app

Pick one of these:

- Double-click `run_brigadeos.sh`. If Ubuntu asks what to do, choose **Run**
  or **Run as a Program**.
- Or, in that folder, right-click an empty spot, choose **Open in Terminal**,
  and type:

      ./run_brigadeos.sh

The first time, the app asks for your currency ($, £ or €). This is locked
after you choose, so pick the one you actually use. A restaurant or kitchen
name is optional; you can add or change it later in Settings.

### 4. Add a desktop / applications-menu launcher (optional)

You can start BrigadeOS from the Ubuntu applications menu:

1. In the unzipped `BrigadeOS-0.3.0-beta` folder, right-click an empty spot
   and choose **Open in Terminal**.
2. Type this and press Enter:

       ./install-launcher.sh

3. Search for **BrigadeOS** in the Ubuntu applications menu and open it.

Leave the unzipped folder where it is. The launcher starts the app from that
folder, so do not delete or move it after this step. If you do move it, run
`./install-launcher.sh` again from the new location.

You can also double-click `BrigadeOS.desktop` inside the unzipped folder. The
first time, Ubuntu 24.04 may require you to right-click it and choose
**Allow Launching**.

## Install on Windows

1. Install Python from [https://www.python.org/downloads/](https://www.python.org/downloads/).
   On the first installer screen, tick **Add python.exe to PATH**. Leave the
   **tcl/tk** option ticked (it is included by default).
2. Right-click `BrigadeOS-0.3.0-beta.zip` and choose **Extract All…**. Open the
   new folder.
3. Double-click `run_brigadeos.pyw`. A console window should not appear; the
   BrigadeOS window opens on its own.

The first time, the app asks for your currency and an optional restaurant name,
the same as on Ubuntu.

## Your data

Everything saves automatically to one file:

- Ubuntu / Linux / Mac: `~/BrigadeOS/brigadeos.db`
- Windows: `C:\Users\<you>\BrigadeOS\brigadeos.db`

Copy that file and you copy your kitchen. Backups and restore points are
handled in **Settings & Backup**. To use a different file, set the
`BRIGADEOS_DB` environment variable to its path.

## What it does

**Inventory.** Six storage areas in tabs: Dry, Cold, Freezer, House-Made, Bar,
Chemical. Add, edit (or double-click) and delete items. Lists are alphabetical.
Par is typed by you, in the unit the item is counted or bought in. Leave it
blank for no par. A row turns red and says LOW only when a par is set and on
hand is below it. House-Made items never have a par. Purchased items show the
reminder “Check the vendor label for allergens.” House-Made items have a
single allergen checkbox.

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
taste”). They never enter the food total; the Q-factor covers them.

Cost card math: line total = unit qty × unit cost; food total = sum of lines;
Q-factor money = food total × Q% (default 8); total after Q-factor = food
total + Q money; portion cost = total after Q-factor ÷ portions; suggested
selling price = portion cost ÷ COGS% (default 32); Gross Profit at that price
= suggested selling price − portion cost. An optional Menu price box lets you
type the actual menu price. When it is filled in, the card also shows the real
food cost % (portion cost ÷ menu price) and the Gross Profit at that price.
When it is blank, only the suggested figures show.

Purchased items cost by EP: price ÷ amount bought ÷ yield %. House-Made items
cost per L or kg; link a recipe (or press “Make House-Made item”) and that
cost becomes the recipe’s food total ÷ its batch yield, so price changes flow
through.

Method steps have an optional temperature (°C or °F, the other shown beside
it) and time, a notes box, a hand-typed Station, and a holding temperature.
An allergen flag appears on both views when a dish uses a House-Made item
with its box ticked. Scale… uses factor = new main-item weight ÷ original (or
new batch ÷ original batch). The scaled copy prints as its own PDF with the
factor and date; the saved dish is unchanged. Print opens a PDF in your PDF
viewer; Save PDF… saves it (Downloads by default). “Show units” switches the
screen and printout between Metric and U.S. It only changes the display,
never the numbers you typed.

**Inventory Count.** One tab per storage area. Click an item, type what is on
the shelf, press Enter: it saves and moves to the next item. Print or Save
PDF makes a count sheet, one page per area, with a blank “Counted” column.

**Order Sheet.** Purchased items with a par that are below it, grouped by
vendor (A–Z, items with no vendor last under “No vendor entered”). Each line:
item, par, order quantity. Order quantity = par − on hand, rounded up to a
whole unit (or a whole case when Vendor sells by is set), never below zero.
House-Made items are never listed. The app only makes the PDF; you email it
yourself.

**Settings & Backup.** Restaurant name, currency (shown, locked), and the
page size used for every printout and PDF (A4 is the default; Letter is the
other choice). Change page size here only. **Back up now** saves a dated copy
(default `~/BrigadeOS/backups`). You can choose another folder or a USB
stick. **Restore** from a backup file or an automatic restore point asks
first and saves a safety copy of your current data. The last backup date is
shown, with a gentle reminder after 7 days without a backup. Automatic
restore points (one a day, the newest 10) are kept in `~/BrigadeOS/snapshots`.
Nothing leaves the computer.

## Tests

    python3 -m unittest discover -s tests -v

(The GUI smoke test is skipped when there is no display.)

## Tech notes

Python + Tkinter (built into Python) + SQLite (built into Python). No
third-party packages. `tools/seed_demo.py` and `tools/make_screenshots.py`
make a throwaway demo database and screenshots.

## License

GNU General Public License v3.0 or later. See `LICENSE`.
