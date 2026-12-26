# BrigadeOS - free chef recipe and costing app.
# Copyright (C) 2026 Brigade Open Source contributors.
# Licensed under the GNU General Public License v3.0 or later. See LICENSE.
"""0.3.28: Windows taskbar icon helpers.

On Windows the taskbar button belongs to the process that owns the window. BrigadeOS is
started by pythonw.exe, so unless Windows is told the process is its own app, the taskbar
shows the Python icon even when the window itself has the toque. Two things fix that:

1. set_windows_app_id() gives the process its own AppUserModelID ("BrigadeOS.App").
   It must run BEFORE the first Tk window is made, so App.__init__ calls it before
   tk.Tk.__init__ (and __main__ calls it too, before importing the screens).
2. apply_windows_taskbar_icon() puts the toque straight onto the real Win32 top-level
   window (the wrapper Tk puts around its window, GetParent of winfo_id()) with
   WM_SETICON, for both the big icon (taskbar) and the small icon (title bar).

Every Win32 call is behind sys.platform == "win32" and wrapped in try/except, so Linux
and macOS never touch ctypes.windll and a failure never stops the app from starting.
The Win32 libraries can be passed in, so the helpers can be tested with fakes on Linux.
"""
import sys

WINDOWS_APP_ID = "BrigadeOS.App"

# Win32 constants (winuser.h)
WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
SM_CXICON, SM_CYICON = 11, 12
SM_CXSMICON, SM_CYSMICON = 49, 50


def _is_windows(platform):
    return (sys.platform if platform is None else platform) == "win32"


def set_windows_app_id(platform=None, shell32=None):
    """Tell Windows this process is BrigadeOS, not Python. Call before tk.Tk().
    Returns True when the call was made, False when skipped or failed."""
    if not _is_windows(platform):
        return False
    try:
        import ctypes
        if shell32 is None:
            shell32 = ctypes.windll.shell32
        fn = shell32.SetCurrentProcessExplicitAppUserModelID
        try:
            # The AppID is a wide (UTF-16) string; say so explicitly.
            fn.argtypes = [ctypes.c_wchar_p]
            fn.restype = ctypes.c_long          # HRESULT, 0 means OK
        except (AttributeError, TypeError):
            pass
        result = fn(WINDOWS_APP_ID)
        return result in (0, None)
    except Exception:
        return False


def _as_int(handle):
    if handle is None:
        return 0
    if isinstance(handle, int):
        return handle
    value = getattr(handle, "value", handle)
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def windows_frame_hwnd(root, user32):
    """The Win32 top-level window Windows shows on the taskbar. Tk's winfo_id() is the
    inner window; its parent is the wrapper with the title bar. Falls back to
    winfo_id() when there is no parent."""
    inner = int(root.winfo_id())
    try:
        parent = _as_int(user32.GetParent(inner))
    except Exception:
        parent = 0
    return parent or inner


def _metric(user32, index, fallback):
    try:
        value = int(user32.GetSystemMetrics(index))
        return value if value > 0 else fallback
    except Exception:
        return fallback


def apply_windows_taskbar_icon(root, ico_path, platform=None, user32=None):
    """Put the toque on the Win32 top-level window with WM_SETICON (ICON_BIG for the
    taskbar, ICON_SMALL for the title bar). Safe to call again after the window is
    shown. Returns True when both icons were sent, False when skipped or failed."""
    if not _is_windows(platform):
        return False
    try:
        import ctypes
        import os
        if not ico_path or not os.path.exists(ico_path):
            return False
        ico_path = os.path.abspath(ico_path)
        if user32 is None:
            user32 = ctypes.windll.user32
        try:
            user32.GetParent.argtypes = [ctypes.c_void_p]
            user32.GetParent.restype = ctypes.c_void_p
            user32.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
                                          ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            user32.LoadImageW.restype = ctypes.c_void_p
            user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                            ctypes.c_void_p, ctypes.c_void_p]
            user32.SendMessageW.restype = ctypes.c_void_p
        except (AttributeError, TypeError):
            pass

        hwnd = windows_frame_hwnd(root, user32)
        if not hwnd:
            return False

        # Ask for the sizes Windows uses at the current display scaling (32/16 at 100%,
        # 40/20 at 125%, 48/24 at 150%); the .ico holds every standard size.
        big_w = _metric(user32, SM_CXICON, 32)
        big_h = _metric(user32, SM_CYICON, 32)
        small_w = _metric(user32, SM_CXSMICON, 16)
        small_h = _metric(user32, SM_CYSMICON, 16)

        ok = True
        for which, w, h in ((ICON_BIG, big_w, big_h), (ICON_SMALL, small_w, small_h)):
            hicon = _as_int(user32.LoadImageW(None, ico_path, IMAGE_ICON, w, h,
                                              LR_LOADFROMFILE))
            if not hicon:
                ok = False
                continue
            # Keep the handles alive for as long as the window uses them.
            kept = getattr(root, "_win_icon_handles", None)
            if kept is None:
                kept = root._win_icon_handles = []
            kept.append(hicon)
            user32.SendMessageW(hwnd, WM_SETICON, which, hicon)
        return ok
    except Exception:
        return False
