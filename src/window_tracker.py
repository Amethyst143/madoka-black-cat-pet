"""Cross-platform window detection (Windows Z-order DWM detection + safe macOS no-op fallback)."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class WindowBounds:
    hwnd: int
    left: int
    top: int
    right: int
    bottom: int
    title: str

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    dwmapi = ctypes.windll.dwmapi
    DWMWA_EXTENDED_FRAME_BOUNDS = 9
    DWMWA_CLOAKED = 14
    GWL_EXSTYLE = -20
    WS_EX_TOOLWINDOW = 0x00000080

    IGNORED_CLASSES = {
        "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
        "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland",
        "Windows.UI.Core.CoreWindow", "MultitaskingViewFrame",
        "ForegroundStaging", "ApplicationManager_DesktopShellWindow",
        "IslandWindow", "Shell_InputSwitchTopLevelWindow",
    }

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", wintypes.LONG), ("top", wintypes.LONG),
            ("right", wintypes.LONG), ("bottom", wintypes.LONG),
        ]

    def _get_window_text(hwnd: int) -> str:
        length = user32.GetWindowTextLengthW(wintypes.HWND(hwnd))
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(wintypes.HWND(hwnd), buf, length + 1)
        return buf.value

    def _get_class_name(hwnd: int) -> str:
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(wintypes.HWND(hwnd), buf, 256)
        return buf.value

    def _get_window_pid(hwnd: int) -> int:
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        return int(pid.value)

    def _is_cloaked(hwnd: int) -> bool:
        cloaked = wintypes.DWORD(0)
        hr = dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), wintypes.DWORD(DWMWA_CLOAKED),
            ctypes.byref(cloaked), ctypes.sizeof(cloaked),
        )
        return hr == 0 and cloaked.value != 0

    def get_window_bounds(hwnd: int, own_hwnd: int, allow_maximized: bool = False) -> WindowBounds | None:
        if not hwnd or hwnd == own_hwnd:
            return None
        if not user32.IsWindow(wintypes.HWND(hwnd)) or not user32.IsWindowVisible(wintypes.HWND(hwnd)):
            return None
        if user32.IsIconic(wintypes.HWND(hwnd)):
            return None
        if not allow_maximized and user32.IsZoomed(wintypes.HWND(hwnd)):
            return None
        if _get_window_pid(hwnd) == os.getpid() or _is_cloaked(hwnd):
            return None
        if user32.GetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            return None
        if _get_class_name(hwnd) in IGNORED_CLASSES:
            return None
        title = _get_window_text(hwnd)
        if not title or title == "MadokaBlackCat":
            return None
        rect = RECT()
        hr = dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
            ctypes.byref(rect), ctypes.sizeof(rect),
        )
        if hr != 0 and not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return None
        if (rect.right - rect.left) < 200 or (rect.bottom - rect.top) < 120:
            return None
        return WindowBounds(hwnd, rect.left, rect.top, rect.right, rect.bottom, title)

    def get_topmost_perch_target(own_hwnd: int) -> WindowBounds | None:
        found: list[WindowBounds] = []
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd: int, _lp: int) -> bool:
            b = get_window_bounds(int(hwnd), own_hwnd)
            if b is not None:
                found.append(b)
                return False
            return True

        user32.EnumWindows(EnumWindowsProc(cb), 0)
        return found[0] if found else None

    def find_perch_window_below(own_hwnd: int, cx: int, fy: int, tolerance_px: int = 90) -> WindowBounds | None:
        found: list[WindowBounds] = []
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd: int, _lp: int) -> bool:
            b = get_window_bounds(int(hwnd), own_hwnd)
            if b is not None and b.left + 16 <= cx <= b.right - 16 and abs(b.top - fy) <= tolerance_px:
                found.append(b)
                return False
            return True

        user32.EnumWindows(EnumWindowsProc(cb), 0)
        return found[0] if found else None
else:
    def get_window_bounds(hwnd: int, own_hwnd: int, allow_maximized: bool = False) -> WindowBounds | None:
        return None

    def get_topmost_perch_target(own_hwnd: int) -> WindowBounds | None:
        return None

    def find_perch_window_below(own_hwnd: int, cx: int, fy: int, tolerance_px: int = 90) -> WindowBounds | None:
        return None
