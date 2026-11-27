# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Shared colours and helpers for the screens."""
CHARCOAL = "#2B2E33"
STEEL = "#7A8794"
BG = "#F4F5F6"
DISABLED_FG = "#A3A9AF"
LOW_BG = "#F6D5D0"
LOW_FG = "#8A1C12"
ALLERGEN_FG = "#8A5A00"

HEADLESS_DIALOGS = False  # tests set this so dialogs don't wait for the window manager


def modal(win, app):
    win.transient(app)
    if HEADLESS_DIALOGS:
        return
    win.wait_visibility()
    win.grab_set()
