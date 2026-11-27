# Changelog

## 0.3.1-beta (2026-11-27) - tester fixes

Fixes from Derrek's test of 0.3.0-beta on his own Ubuntu PC.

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
