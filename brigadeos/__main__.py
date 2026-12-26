# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
import sys


def set_windows_app_id():
    """0.3.24: tell Windows this is BrigadeOS, not Python, so the taskbar shows the
    BrigadeOS toque instead of the Python script icon. Must run before tk.Tk().
    0.3.28: the Win32 call lives in brigadeos.winicon, and App.__init__ calls it again
    right before tk.Tk.__init__, so it is set whichever way BrigadeOS is started."""
    from .winicon import set_windows_app_id as _set
    return _set()


def main():
    set_windows_app_id()
    try:
        from .ui import App
    except ImportError as e:
        print(
            "BrigadeOS needs Python 3.9 or later, with the window toolkit (tkinter).\n"
            "  Windows: install Python from https://www.python.org/downloads/\n"
            "           On the first screen, tick Add python.exe to PATH, and leave tcl/tk ticked.\n"
            "  Mac:     install Python from https://www.python.org/downloads/\n"
            "  Ubuntu:  sudo apt install python3-tk\n",
            e,
        )
        sys.exit(1)
    App().mainloop()


if __name__ == "__main__":
    main()
