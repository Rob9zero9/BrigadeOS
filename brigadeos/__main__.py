# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
import sys


def main():
    try:
        from .ui import App
    except ImportError as e:
        print("BrigadeOS needs Python 3.9+ with Tk (tkinter). On Ubuntu: "
              "sudo apt install python3-tk\n", e)
        sys.exit(1)
    App().mainloop()


if __name__ == "__main__":
    main()
