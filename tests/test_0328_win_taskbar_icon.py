# BrigadeOS - GPL-3.0-or-later. See LICENSE.
"""Next update: Windows 11 taskbar shows the BrigadeOS toque instead of the Python icon.

The Win32 calls are checked with fakes, so these tests run on Linux. The Linux icon
behavior (every PNG size handed to iconphoto) is checked too."""
import ctypes
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_031 import HAVE_DISPLAY, make_app  # noqa: E402
from brigadeos import winicon  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
ICO = os.path.join(ROOT, "brigadeos", "assets", "icon", "brigadeos.ico")

INNER = 0x1111
WRAPPER = 0x7FF6ABCD1234          # bigger than 32 bits, like a real 64-bit HWND
BIG_ICON = 0xA001
SMALL_ICON = 0xA002


class FakeRoot:
    def __init__(self, hwnd=INNER):
        self.hwnd = hwnd

    def winfo_id(self):
        return self.hwnd


class FakeUser32:
    def __init__(self, parent=WRAPPER, fail=None, metrics=None):
        self.parent = parent
        self.fail = fail
        self.metrics = metrics or {}
        self.calls = []

    def GetParent(self, hwnd):
        self.calls.append(("GetParent", hwnd))
        if self.fail == "GetParent":
            raise OSError("boom")
        return self.parent

    def GetSystemMetrics(self, index):
        self.calls.append(("GetSystemMetrics", index))
        if self.fail == "GetSystemMetrics":
            raise OSError("boom")
        return self.metrics.get(index, 0)

    def LoadImageW(self, inst, path, kind, w, h, flags):
        self.calls.append(("LoadImageW", inst, path, kind, w, h, flags))
        if self.fail == "LoadImageW":
            raise OSError("boom")
        if self.fail == "LoadImageW-null":
            return None
        return BIG_ICON if w >= 32 else SMALL_ICON

    def SendMessageW(self, hwnd, msg, wparam, lparam):
        self.calls.append(("SendMessageW", hwnd, msg, wparam, lparam))
        if self.fail == "SendMessageW":
            raise OSError("boom")
        return 0

    def named(self, name):
        return [c for c in self.calls if c[0] == name]


class FakeShell32:
    def __init__(self, result=0, fail=False):
        self.result = result
        self.fail = fail
        self.ids = []
        outer = self

        class Fn:
            def __call__(self, app_id):
                if outer.fail:
                    raise OSError("boom")
                outer.ids.append(app_id)
                return outer.result
        self.SetCurrentProcessExplicitAppUserModelID = Fn()


class AppUserModelID(unittest.TestCase):
    def test_sets_brigadeos_app_id_on_windows(self):
        shell32 = FakeShell32()
        self.assertTrue(winicon.set_windows_app_id(platform="win32", shell32=shell32))
        self.assertEqual(shell32.ids, ["BrigadeOS.App"])

    def test_skipped_off_windows(self):
        for plat in ("linux", "darwin"):
            shell32 = FakeShell32()
            self.assertFalse(winicon.set_windows_app_id(platform=plat, shell32=shell32))
            self.assertEqual(shell32.ids, [])

    def test_real_platform_here_is_not_windows_and_is_skipped(self):
        if sys.platform == "win32":
            self.skipTest("running on Windows")
        self.assertFalse(winicon.set_windows_app_id())
        self.assertFalse(hasattr(ctypes, "windll") and False)

    def test_failure_is_quiet(self):
        self.assertFalse(winicon.set_windows_app_id(platform="win32",
                                                    shell32=FakeShell32(fail=True)))
        self.assertFalse(winicon.set_windows_app_id(platform="win32", shell32=object()))

    def test_main_sets_app_id_before_importing_the_screens(self):
        import inspect
        from brigadeos import __main__ as m
        src = inspect.getsource(m.main)
        self.assertLess(src.index("set_windows_app_id()"), src.index("from .ui import App"))


@unittest.skipUnless(HAVE_DISPLAY, "needs a display")
class AppStartupOrder(unittest.TestCase):
    def _order(self, platform):
        import tkinter as tk
        from brigadeos import ui
        order = []
        real = tk.Tk.__init__

        def tk_init(self, *a, **k):
            order.append("tk")
            return real(self, *a, **k)

        def app_id(*a, **k):
            order.append("appid")
            return True

        with mock.patch.object(sys, "platform", platform), \
                mock.patch.object(tk.Tk, "__init__", tk_init), \
                mock.patch.object(winicon, "set_windows_app_id", app_id), \
                mock.patch.object(ui.App, "_apply_windows_taskbar_icon", lambda self, e=None: False):
            app, _db = make_app()
        app.destroy()
        return order

    def test_app_id_is_set_before_tk_window_on_windows(self):
        order = self._order("win32")
        self.assertIn("appid", order)
        self.assertIn("tk", order)
        self.assertLess(order.index("appid"), order.index("tk"))

    def test_linux_startup_still_opens(self):
        order = self._order("linux")
        self.assertIn("tk", order)


class TaskbarIcon(unittest.TestCase):
    def test_sets_big_and_small_icons_on_the_wrapper_window(self):
        u = FakeUser32()
        root = FakeRoot()
        self.assertTrue(winicon.apply_windows_taskbar_icon(root, ICO, platform="win32", user32=u))
        self.assertEqual(u.named("GetParent"), [("GetParent", INNER)])
        loads = u.named("LoadImageW")
        self.assertEqual(len(loads), 2)
        for c in loads:
            self.assertIsNone(c[1])
            self.assertEqual(c[2], os.path.abspath(ICO))
            self.assertEqual(c[3], winicon.IMAGE_ICON)
            self.assertEqual(c[6], winicon.LR_LOADFROMFILE)
        # no metrics from the fake: falls back to 32x32 big and 16x16 small
        self.assertEqual([(c[4], c[5]) for c in loads], [(32, 32), (16, 16)])
        self.assertEqual(u.named("SendMessageW"), [
            ("SendMessageW", WRAPPER, winicon.WM_SETICON, winicon.ICON_BIG, BIG_ICON),
            ("SendMessageW", WRAPPER, winicon.WM_SETICON, winicon.ICON_SMALL, SMALL_ICON),
        ])
        self.assertEqual(root._win_icon_handles, [BIG_ICON, SMALL_ICON])

    def test_uses_display_scaling_sizes(self):
        u = FakeUser32(metrics={11: 48, 12: 48, 49: 24, 50: 24})    # 150% scaling
        winicon.apply_windows_taskbar_icon(FakeRoot(), ICO, platform="win32", user32=u)
        self.assertEqual([(c[4], c[5]) for c in u.named("LoadImageW")], [(48, 48), (24, 24)])

    def test_falls_back_to_inner_window_when_no_parent(self):
        for parent in (0, None):
            u = FakeUser32(parent=parent)
            winicon.apply_windows_taskbar_icon(FakeRoot(), ICO, platform="win32", user32=u)
            self.assertEqual({c[1] for c in u.named("SendMessageW")}, {INNER})

    def test_skipped_off_windows(self):
        for plat in ("linux", "darwin"):
            u = FakeUser32()
            self.assertFalse(winicon.apply_windows_taskbar_icon(FakeRoot(), ICO,
                                                                platform=plat, user32=u))
            self.assertEqual(u.calls, [])

    def test_missing_ico_does_nothing(self):
        u = FakeUser32()
        self.assertFalse(winicon.apply_windows_taskbar_icon(
            FakeRoot(), os.path.join(ROOT, "no-such.ico"), platform="win32", user32=u))
        self.assertEqual(u.calls, [])

    def test_degrades_gracefully_when_any_win32_call_raises(self):
        for fail in ("GetParent", "GetSystemMetrics", "LoadImageW", "SendMessageW"):
            u = FakeUser32(fail=fail)
            try:
                result = winicon.apply_windows_taskbar_icon(FakeRoot(), ICO,
                                                            platform="win32", user32=u)
            except Exception as e:      # noqa: BLE001
                self.fail(f"{fail} raised {e!r}")
            if fail in ("LoadImageW", "SendMessageW"):
                self.assertFalse(result, fail)
        u = FakeUser32(fail="LoadImageW-null")
        self.assertFalse(winicon.apply_windows_taskbar_icon(FakeRoot(), ICO,
                                                            platform="win32", user32=u))
        self.assertEqual(u.named("SendMessageW"), [])
        # a broken library object
        self.assertFalse(winicon.apply_windows_taskbar_icon(FakeRoot(), ICO,
                                                            platform="win32", user32=object()))

    def test_constants_match_winuser_h(self):
        self.assertEqual((winicon.WM_SETICON, winicon.ICON_SMALL, winicon.ICON_BIG),
                         (0x0080, 0, 1))
        self.assertEqual((winicon.IMAGE_ICON, winicon.LR_LOADFROMFILE), (1, 0x0010))


class IconFile(unittest.TestCase):
    def test_ico_has_every_windows_size(self):
        from PIL import Image
        self.assertTrue(os.path.isfile(ICO))
        with Image.open(ICO) as ico:
            sizes = {w for w, _h in ico.ico.sizes()}
        self.assertTrue({16, 24, 32, 48, 64, 128, 256} <= sizes, sizes)


@unittest.skipUnless(HAVE_DISPLAY, "needs a display")
class LinuxIconUnchanged(unittest.TestCase):
    def test_linux_still_hands_every_size_to_iconphoto_and_skips_win32(self):
        if sys.platform == "win32":
            self.skipTest("running on Windows")
        from brigadeos.ui import App
        seen = []
        real = App.iconphoto

        def spy(self, default, *imgs):
            seen.extend(int(i.width()) for i in imgs)
            return real(self, default, *imgs)

        with mock.patch.object(App, "iconphoto", spy), \
                mock.patch.object(winicon, "apply_windows_taskbar_icon") as apply:
            app, _db = make_app()
            try:
                app.update()
                self.assertEqual(sorted(seen), [16, 24, 32, 48, 64, 128, 256])
                self.assertFalse(app._apply_windows_taskbar_icon())
                apply.assert_not_called()
                self.assertFalse(hasattr(app, "_win_icon_handles"))
            finally:
                app.destroy()


if __name__ == "__main__":
    unittest.main()
