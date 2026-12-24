# Getting started on Windows, Mac, Linux

You do not need to be a programmer. BrigadeOS runs on this computer only. Nothing
is sent anywhere.

You need Python 3.9 or later, with the window toolkit that comes with it
(tkinter). The steps below are in plain words for each kind of computer.

## 1. Unzip BrigadeOS

1. Download `BrigadeOS-0.3.26-beta.zip`.
2. Unzip it (Windows: right-click and choose **Extract All…**; Mac: double-click
   the zip; Linux: right-click and choose **Extract Here**).
3. Open the new folder, named `BrigadeOS-0.3.26-beta`. Leave this folder where
   you can find it; the app runs from it.

## 2. Start the app

### Windows

1. If Python is not already installed, get it from
   [https://www.python.org/downloads/](https://www.python.org/downloads/).
   On the first installer screen, tick **Add python.exe to PATH**. Leave the
   **tcl/tk** option ticked (it is included by default).
2. In the unzipped folder, double-click `run_brigadeos.bat`.
3. If Python is missing, or the window toolkit is not there, a short message
   explains what to do, with the python.org link and a reminder to tick
   **Add python.exe to PATH**. Follow that, then double-click the file again.

A console window may flash and close; the BrigadeOS window then opens on its
own. You can also double-click `run_brigadeos.pyw` once Python is on the PATH.

**Desktop shortcut (0.3.22).** Double-click `create_windows_shortcut.bat` once. It puts a
BrigadeOS shortcut with the toque icon on your Desktop. If you move the BrigadeOS folder,
double-click it again.

### Mac

1. If Python is not already installed, get it from
   [https://www.python.org/downloads/](https://www.python.org/downloads/).
2. In the unzipped folder, double-click `run_brigadeos.command`.
3. The first time, macOS may ask whether to open it. Choose **Open**. If it
   says the file cannot be opened because it is from the internet, right-click
   (or Control-click) `run_brigadeos.command`, choose **Open**, then confirm.
4. If Python is missing, a short message explains how to install it. Then
   double-click the file again.

### Linux (Ubuntu and others)

Ubuntu already has Python. BrigadeOS also needs the toolkit that draws its
windows.

1. Open the **Terminal** app.
2. Type these two lines, pressing Enter after each. It will ask for your
   computer password; that is normal, and nothing is typed on screen as you
   enter it:

       sudo apt update
       sudo apt install python3-tk

   On Fedora, use: `sudo dnf install python3-tkinter`

3. If it asks “Do you want to continue?”, type `Y` and press Enter.
4. In the unzipped folder, double-click `run_brigadeos.sh`. If the computer
   asks what to do, choose **Run** or **Run as a Program**. Or, in that folder,
   right-click an empty spot, choose **Open in Terminal**, and type:

       ./run_brigadeos.sh

You can also add BrigadeOS to the applications menu. In the unzipped folder,
open a terminal and type `./install-launcher.sh`, then search for **BrigadeOS**
in the menu. Leave the unzipped folder where it is; if you move it, run that
command again from the new location. You can also double-click
`BrigadeOS.desktop` inside the folder. The first time, Ubuntu 24.04 may
require you to right-click it and choose **Allow Launching**.

## The first time

The app asks for your currency: USD, CAD, AUD or NZD (all $), KRW (₩), GBP (£)
or EUR (€). You can change it later in
Settings, but prices you already typed are **not** converted, so you would
have to re-enter them. A restaurant or kitchen name is optional; you can add
or change it later in Settings.

Open **How to Use BrigadeOS** on the home menu for a short walk-through.

## Your data

Everything saves automatically to one file in a BrigadeOS folder in your home
folder:

- Windows: `C:\Users\<you>\BrigadeOS\brigadeos.db`
- Mac: `/Users/<you>/BrigadeOS/brigadeos.db`
- Linux: `/home/<you>/BrigadeOS/brigadeos.db`

Copy that file and you copy your kitchen. Backups and restore points are
handled in **Settings & Backup**. To use a different file, set the
`BRIGADEOS_DB` environment variable to its path.

Updating is the same idea on every computer: unzip the new copy, start it the
same way as above. Your data stays in that BrigadeOS folder in your home
folder, so it carries over.


## Optional: USDA Nutrition Add-on

The Nutrition screen works offline using the optional `usda_sr_legacy.db`
add-on (USDA FoodData Central SR Legacy, April 2018). If you do not install
it, the rest of BrigadeOS still opens and runs normally. To enable USDA food
search, drop `usda_sr_legacy.db` into your `~/BrigadeOS/` folder or into
the app's `addons/` folder.
