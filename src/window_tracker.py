"""Windows foreground window detection for letting the black kitty perch on app titlebars."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

DWMWA_EXTENDED_FRAME_BOUNDS = 9

IGNORED_CLASSES = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "NotifyIconOverflowWindow",
    "TopLevelWindowForOverflowXamlIsland",
    "Windows.UI.Core.CoreWindow",
    "MultitaskingViewFrame",
    "ForegroundStaging",
    "ApplicationManager_DesktopShellWindow",
}


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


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


def _get_window_text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _get_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _get_visible_rect(hwnd: int) -> RECT | None:
    rect = RECT()
    hr = dwmapi.DwmGetWindowAttribute(
        wintypes.HWND(hwnd),
        wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
        ctypes.byref(rect),
        ctypes.sizeof(rect),
    )
    if hr != 0:
        if not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            return None
    return rect


def get_window_bounds(hwnd: int, own_hwnd: int) -> WindowBounds | None:
    """Return visible physical-pixel bounds for a valid perchable window, or None."""
    if not hwnd or hwnd == own_hwnd:
        return None
    if not user32.IsWindow(wintypes.HWND(hwnd)):
        return None
    if not user32.IsWindowVisible(wintypes.HWND(hwnd)):
        return None
    if user32.IsIconic(wintypes.HWND(hwnd)):
        return None

    cls = _get_class_name(hwnd)
    if cls in IGNORED_CLASSES:
        return None

    rect = _get_visible_rect(hwnd)
    if rect is None:
        return None
    if (rect.right - rect.left) < 220 or (rect.bottom - rect.top) < 120:
        return None

    title = _get_window_text(hwnd)
    if not title:
        return None

    return WindowBounds(
        hwnd=hwnd,
        left=rect.left,
        top=rect.top,
        right=rect.right,
        bottom=rect.bottom,
        title=title,
    )


def get_foreground_perch_target(own_hwnd: int) -> WindowBounds | None:
    """Return the active foreground application window if it can be perched on."""
    hwnd = int(user32.GetForegroundWindow())
    return get_window_bounds(hwnd, own_hwnd)


def find_perch_window_below(
    own_hwnd: int,
    center_x_phys: int,
    feet_y_phys: int,
    tolerance_px: int = 75,
) -> WindowBounds | None:
    """Find the top-most visible app window whose top edge is right under the dropped cat."""
    found: list[WindowBounds] = []

    EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        bounds = get_window_bounds(int(hwnd), own_hwnd)
        if bounds is not None:
            if (
                bounds.left + 20 <= center_x_phys <= bounds.right - 20
                and abs(bounds.top - feet_y_phys) <= tolerance_px
            ):
                found.append(bounds)
                return False  # Top-most match found in Z-order
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return found[0] if found else None
