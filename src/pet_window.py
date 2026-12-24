"""Main transparent desktop pet window with cel-shaded art, cursor chase, stroke petting, window perching, and daily fortunes."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import math
import random
import sys
import time
import winreg
from dataclasses import dataclass

from PySide6.QtCore import QAbstractNativeEventFilter, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from src.animator import CatAnimator
from src.config import PetConfig
from src.fortune import (
    get_daily_fortune,
    get_periodic_care_quote,
    get_time_greeting,
    today_key,
)
from src.fortune_dialog import FortuneCardDialog
from src.resources import APP_NAME, resource_path
from src.state_machine import PetState, PetStateMachine
from src.window_tracker import (
    WindowBounds,
    find_perch_window_below,
    get_topmost_perch_target,
    get_window_bounds,
)

user32 = ctypes.windll.user32
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_P = 0x50
HOTKEY_CLICK_THROUGH_ID = 0xC471


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    """Listens for global Windows WM_HOTKEY (Ctrl+Alt+P) to toggle click-through anytime."""

    def __init__(self, on_toggle) -> None:
        super().__init__()
        self._on_toggle = on_toggle

    def nativeEventFilter(self, eventType, message):
        try:
            if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_CLICK_THROUGH_ID:
                    self._on_toggle()
                    return True, 0
        except Exception:
            pass
        return False, 0

TICK_MS = 33  # ~30 FPS
BUBBLE_HEADSPACE = 48
DRAG_THRESHOLD_PX = 5

PET_QUOTES = [
    "喵~ ♥",
    "呼噜呼噜…",
    "摸摸头真舒服喵",
    "才不是丘比呢喵！",
    "今天也要元气满满喵♪",
    "蹭蹭你~",
]

STROKE_QUOTES = [
    "呼噜呼噜…好舒服喵 ♥",
    "再多摸摸我嘛~ ♥",
    "咪呜…要融化啦♪",
    "最喜欢被这样撸猫啦 ♥",
]

CHASE_CATCH_QUOTES = [
    "抓到你啦喵！♥",
    "蹭蹭你的鼠标~",
    "逮住啦！再来玩嘛♪",
]

EAT_QUOTES = [
    "小鱼干真好吃♪",
    "嚼嚼嚼…喵！",
    "幸福的味道 ♥",
    "还要一条小鱼干~",
]

WAKE_QUOTES = [
    "唔喵…睡醒啦",
    "伸个懒腰~",
]

PERCH_QUOTES = [
    "跳上来陪你一起看屏幕喵♪",
    "这个窗口顶上好暖和~",
    "我在这里监督你哦喵 ♥",
]

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass
class FloatingParticle:
    x: float
    y: float
    vx: float
    vy: float
    text: str
    color: QColor
    life_ms: int
    max_life_ms: int


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> bool:
    """Enable or disable Windows login autostart for the current executable."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    script = resource_path("main.py")
                    cmd = f'"{sys.executable}" "{script}"'
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


class BlackCatPetWindow(QWidget):
    """Frameless, cel-shaded, translucent Windows desktop pet window."""

    def __init__(self) -> None:
        super().__init__()
        self.config = PetConfig.load()
        self.fsm = PetStateMachine()
        self.animator = CatAnimator(
            scale=self.config.scale,
            show_ribbon=self.config.show_ribbon,
        )

        # Physics state
        self.vy: float = 0.0
        self.gravity: float = 1.2
        self.walk_speed: float = 2.4
        self.chase_speed: float = 4.6

        # Pointer / drag state
        self._left_pressed = False
        self._dragging = False
        self._press_global = QPoint()
        self._drag_offset = QPoint()

        # Real stroke-to-purr petting gesture tracker
        self._last_hover_pos: QPoint | None = None
        self._last_hover_time: float = 0.0
        self._stroke_distance: float = 0.0
        self._stroke_reversals: int = 0
        self._last_stroke_dx_sign: int = 0
        self._stroke_cooldown_until: float = 0.0

        # Cursor chase catch cooldown
        self._chase_catch_cooldown_until: float = 0.0

        # Window perching state
        self._perched_hwnd: int | None = None
        self._perch_rel_x: int = 0
        self._last_care_check: float = time.monotonic()

        # Floating speech bubble & heart/sparkle particles
        self._bubble_text: str = ""
        self._bubble_ms: int = 0
        self._particles: list[FloatingParticle] = []
        self._fortune_dialog: FortuneCardDialog | None = None

        self._apply_window_flags(initial=True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._update_geometry_for_scale()
        self._place_initial_position()
        self._setup_tray()
        self._setup_global_hotkey()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(TICK_MS)

        self.say(get_time_greeting(), 3400)

    # ------------------------------------------------------------------
    # Global hotkey (Ctrl+Alt+P) & Win32 click-through helper
    # ------------------------------------------------------------------

    def _setup_global_hotkey(self) -> None:
        self._hotkey_registered = False
        self._hotkey_filter = _WinHotkeyFilter(
            lambda: self.toggle_click_through(not self.config.click_through)
        )
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._hotkey_filter)
        ok = user32.RegisterHotKey(
            None,
            HOTKEY_CLICK_THROUGH_ID,
            MOD_CONTROL | MOD_ALT | MOD_NOREPEAT,
            VK_P,
        )
        self._hotkey_registered = bool(ok)

    def _apply_win32_click_through(self, enabled: bool) -> None:
        """Toggle WS_EX_TRANSPARENT directly on our Win32 HWND without destroying the window."""
        hwnd = wintypes.HWND(self._own_hwnd())
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            new_style = ex_style | WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            new_style = (ex_style | WS_EX_LAYERED) & ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
        user32.SetWindowPos(
            hwnd,
            0,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
        )

    # ------------------------------------------------------------------
    # Window flags, sizing, and multi-monitor DPI coordinate helpers
    # ------------------------------------------------------------------

    def _own_hwnd(self) -> int:
        return int(self.winId())

    def _apply_window_flags(self, initial: bool = False) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if not initial:
            self.show()
        self._apply_win32_click_through(self.config.click_through)

    def _current_screen(self):
        center = self.frameGeometry().center()
        return QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()

    def _current_work_area(self) -> QRect:
        return self._current_screen().availableGeometry()

    def _dpr(self) -> float:
        return float(self._current_screen().devicePixelRatio() or 1.0)

    def _phys_to_logical(self, px: int, py: int) -> tuple[int, int]:
        dpr = self._dpr()
        return int(round(px / dpr)), int(round(py / dpr))

    def _logical_to_phys(self, lx: int, ly: int) -> tuple[int, int]:
        dpr = self._dpr()
        return int(round(lx * dpr)), int(round(ly * dpr))

    def _ground_y(self, work_area: QRect | None = None) -> int:
        area = work_area or self._current_work_area()
        return area.bottom() - self.height() + 1

    def _update_geometry_for_scale(self) -> None:
        sprite = self.animator.sprite_px
        width = max(sprite, 210)
        height = sprite + BUBBLE_HEADSPACE
        old_bottom = self.y() + self.height()
        old_cx = self.x() + self.width() // 2
        self.setFixedSize(width, height)
        if old_bottom > 0 and self.isVisible():
            self.move(old_cx - width // 2, old_bottom - height)

    def _place_initial_position(self) -> None:
        area = QGuiApplication.primaryScreen().availableGeometry()
        if self.config.last_x is not None:
            x = max(area.left(), min(self.config.last_x, area.right() - self.width()))
        else:
            x = area.center().x() - self.width() // 2
        self.move(x, self._ground_y(area))

    def summon_to_center(self) -> None:
        self._perched_hwnd = None
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.vy = 0.0
        self.fsm.set_state(PetState.IDLE)
        self.move(area.center().x() - self.width() // 2, self._ground_y(area))
        self.say("喵！我回来啦~", 2200)
        self.show()
        self.raise_()

    # ------------------------------------------------------------------
    # Speech bubble & floating heart/sparkle particles
    # ------------------------------------------------------------------

    def say(self, text: str, duration_ms: int = 2400) -> None:
        if not self.config.show_bubbles:
            return
        self._bubble_text = text
        self._bubble_ms = duration_ms
        self.update()

    def _spawn_hearts(self, count: int = 3) -> None:
        cx = self.width() / 2.0
        top_y = self.height() - self.animator.sprite_px + 26
        palette = [
            QColor(255, 118, 174),
            QColor(255, 162, 200),
            QColor(255, 214, 78),
        ]
        symbols = ["♥", "♥", "♪", "✦"]
        for _ in range(count):
            self._particles.append(
                FloatingParticle(
                    x=cx + random.uniform(-34, 34),
                    y=top_y + random.uniform(-6, 12),
                    vx=random.uniform(-0.45, 0.45),
                    vy=random.uniform(-1.35, -0.8),
                    text=random.choice(symbols),
                    color=random.choice(palette),
                    life_ms=900,
                    max_life_ms=900,
                )
            )

    def _update_particles(self) -> None:
        alive: list[FloatingParticle] = []
        for p in self._particles:
            p.life_ms -= TICK_MS
            if p.life_ms > 0:
                p.x += p.vx
                p.y += p.vy
                alive.append(p)
        self._particles = alive

    # ------------------------------------------------------------------
    # Window perching helpers
    # ------------------------------------------------------------------

    def _perch_bounds_logical(self, bounds: WindowBounds) -> tuple[int, int, int]:
        """Convert physical window bounds to logical (left_x, right_x, perch_y)."""
        area = self._current_work_area()
        lx, ly = self._phys_to_logical(bounds.left, bounds.top)
        rx, _ = self._phys_to_logical(bounds.right, bounds.bottom)
        # Tiny visual overlap so paws sit snugly on the window titlebar, clamped inside screen top
        raw_y = ly - self.height() + 6
        min_visible_y = area.top() - BUBBLE_HEADSPACE + 4
        perch_y = max(min_visible_y, raw_y)
        return lx, rx, perch_y

    def _can_perch_on_bounds(self, bounds: WindowBounds) -> bool:
        area = self._current_work_area()
        _, ly = self._phys_to_logical(bounds.left, bounds.top)
        _, by = self._phys_to_logical(bounds.right, bounds.bottom)
        # Reject only windows that span the full work area height (fullscreen/borderless-max)
        if ly <= area.top() + 4 and by >= area.bottom() - 4:
            return False
        return True

    def hop_onto_active_window(self) -> None:
        target = get_topmost_perch_target(self._own_hwnd())
        if target is None or not self._can_perch_on_bounds(target):
            self.say("请先打开一个非最大化/非全屏窗口再叫我跳上去喵~", 2800)
            return
        self._attach_to_window(target, announce=True)

    def _attach_to_window(self, target: WindowBounds, announce: bool = False) -> None:
        lx, rx, perch_y = self._perch_bounds_logical(target)
        min_x = lx
        max_x = max(lx, rx - self.width())
        target_x = max(min_x, min(self.x(), max_x))
        if not announce:
            # Keep horizontal placement near drop position
            pass
        else:
            # Place playfully near the left-center of the window titlebar
            target_x = max(min_x, min(lx + (rx - lx) // 3 - self.width() // 2, max_x))

        self._perched_hwnd = target.hwnd
        self._perch_rel_x = target_x - lx
        self.vy = 0.0
        self.move(target_x, perch_y)
        self.fsm.set_state(PetState.IDLE)
        if announce:
            self.say(random.choice(PERCH_QUOTES), 2600)

    def _detach_from_window(self, say_oops: bool = False) -> None:
        if self._perched_hwnd is not None:
            self._perched_hwnd = None
            self.vy = 0.0
            self.fsm.set_state(PetState.FALL)
            if say_oops:
                self.say("喵呜！窗口不见啦~", 1800)

    # ------------------------------------------------------------------
    # Main 30 FPS game loop
    # ------------------------------------------------------------------

    def _on_tick(self) -> None:
        self._update_particles()

        if self._bubble_ms > 0:
            self._bubble_ms = max(0, self._bubble_ms - TICK_MS)
            if self._bubble_ms == 0:
                self._bubble_text = ""

        # Periodic time-aware gentle care message every ~12 minutes during idle
        now = time.monotonic()
        if now - self._last_care_check > 720 and self.fsm.state == PetState.IDLE:
            self._last_care_check = now
            care = get_periodic_care_quote()
            if care:
                self.say(care, 3200)

        area = self._current_work_area()
        surface_left = area.left()
        surface_right = area.right() - self.width() + 1
        surface_y = self._ground_y(area)

        # Track perched window if currently perched
        if self._perched_hwnd is not None and self.fsm.state != PetState.DRAGGED:
            bounds = get_window_bounds(self._perched_hwnd, self._own_hwnd())
            if bounds is None or not self._can_perch_on_bounds(bounds):
                self._detach_from_window(say_oops=True)
            else:
                lx, rx, perch_y = self._perch_bounds_logical(bounds)
                surface_left = lx
                surface_right = max(lx, rx - self.width())
                surface_y = perch_y
                # Keep riding with window if the user dragged the app window
                expected_x = max(surface_left, min(lx + self._perch_rel_x, surface_right))
                if self.fsm.state not in (PetState.WALK, PetState.CHASE):
                    if self.x() != expected_x or self.y() != surface_y:
                        self.move(expected_x, surface_y)

        # Cursor chase mode logic
        if (
            self.config.chase_cursor
            and not self.config.click_through
            and self.fsm.state not in (PetState.DRAGGED, PetState.FALL, PetState.EAT, PetState.HAPPY)
        ):
            self._tick_chase_cursor(surface_left, surface_right, surface_y, now)
        else:
            if self.fsm.state == PetState.CHASE:
                self.fsm.set_state(PetState.IDLE)
            self.fsm.update(TICK_MS)

        # Advance sprite animation
        self.animator.set_animation(self.fsm.animation_name)
        self.animator.advance(TICK_MS)

        # Movement & physics
        if self.fsm.state == PetState.WALK:
            step = max(1, int(round(self.walk_speed * self.config.scale)))
            nx = self.x() + step * self.fsm.direction
            if nx <= surface_left:
                nx = surface_left
                self.fsm.direction = 1
            elif nx >= surface_right:
                nx = surface_right
                self.fsm.direction = -1
            self.move(nx, surface_y)
            if self._perched_hwnd is not None:
                self._perch_rel_x = nx - surface_left

        elif self.fsm.state == PetState.FALL:
            self.vy += self.gravity
            ny = int(round(self.y() + self.vy))
            gy = self._ground_y(area)
            if ny >= gy:
                self.move(self.x(), gy)
                self.vy = 0.0
                self.fsm.set_state(PetState.IDLE)
                self._save_position()
            else:
                self.move(self.x(), ny)

        elif self.fsm.state not in (PetState.DRAGGED, PetState.CHASE):
            if abs(self.y() - surface_y) > 2:
                self.move(self.x(), surface_y)

        self.update()

    def _tick_chase_cursor(
        self, surface_left: int, surface_right: int, surface_y: int, now: float
    ) -> None:
        cursor = QCursor.pos()
        cat_cx = self.x() + self.width() // 2
        cat_cy = self.y() + self.height() - self.animator.sprite_px // 2
        dx = cursor.x() - cat_cx
        dy = cursor.y() - cat_cy

        # If cursor is right on the kitty -> joyful catch!
        if abs(dx) < 38 and abs(dy) < self.animator.sprite_px * 0.7:
            if now >= self._chase_catch_cooldown_until:
                self._chase_catch_cooldown_until = now + 3.2
                self.fsm.set_state(PetState.HAPPY, duration_ms=1400)
                self._spawn_hearts(3)
                self.say(random.choice(CHASE_CATCH_QUOTES), 1800)
            else:
                self.fsm.set_state(PetState.IDLE, duration_ms=800)
            return

        if abs(dx) > 24:
            self.fsm.state = PetState.CHASE
            self.fsm.direction = 1 if dx > 0 else -1
            step = max(2, int(round(self.chase_speed * self.config.scale)))
            nx = self.x() + min(step, abs(dx)) * self.fsm.direction
            nx = max(surface_left, min(nx, surface_right))
            self.move(nx, surface_y)
            if self._perched_hwnd is not None:
                self._perch_rel_x = nx - surface_left
        else:
            if self.fsm.state == PetState.CHASE:
                self.fsm.set_state(PetState.IDLE, duration_ms=1500)

    # ------------------------------------------------------------------
    # Rendering (smooth cel-shaded sprite + particles + speech bubble)
    # ------------------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        pm = self.animator.current_pixmap(self.fsm.direction)
        sprite_x = (self.width() - pm.width()) // 2
        sprite_y = self.height() - pm.height()
        painter.drawPixmap(sprite_x, sprite_y, pm)

        # Draw floating hearts / sparkles from petting or catching cursor
        if self._particles:
            pfont = QFont("Segoe UI Symbol", 12, QFont.Weight.Bold)
            painter.setFont(pfont)
            for p in self._particles:
                alpha = max(0, min(255, int(255 * (p.life_ms / p.max_life_ms))))
                c = QColor(p.color.red(), p.color.green(), p.color.blue(), alpha)
                painter.setPen(c)
                painter.drawText(int(p.x), int(p.y), p.text)

        if self._bubble_text and self.config.show_bubbles:
            self._draw_bubble(painter, sprite_y)

    def _draw_bubble(self, painter: QPainter, sprite_top_y: int) -> None:
        font = QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._bubble_text)
        text_h = fm.height()

        pad_x = 11
        pad_y = 5
        bw = min(self.width() - 4, text_w + pad_x * 2)
        bh = text_h + pad_y * 2
        bx = (self.width() - bw) // 2
        min_by = max(2, self._current_work_area().top() - self.y() + 4)
        by = max(min_by, sprite_top_y - bh - 4)

        alpha = 242 if self._bubble_ms > 350 else int(242 * (self._bubble_ms / 350.0))
        bg = QColor(26, 24, 38, alpha)
        border = (
            QColor(255, 134, 184, alpha)
            if self.config.show_ribbon
            else QColor(255, 214, 72, alpha)
        )
        text_color = QColor(255, 250, 244, alpha)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.6))
        painter.drawRoundedRect(bx, by, bw, bh, 9, 9)

        painter.setPen(text_color)
        painter.drawText(
            QRect(bx, by, bw, bh),
            Qt.AlignmentFlag.AlignCenter,
            self._bubble_text,
        )

    # ------------------------------------------------------------------
    # Mouse interaction (pet / stroke-to-purr / feed / drag-to-perch)
    # ------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._left_pressed = True
            self._dragging = False
            self._press_global = event.globalPosition().toPoint()
            self._drag_offset = self._press_global - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._left_pressed and (event.buttons() & Qt.MouseButton.LeftButton):
            cur = event.globalPosition().toPoint()
            if not self._dragging and (cur - self._press_global).manhattanLength() >= DRAG_THRESHOLD_PX:
                self._dragging = True
                self._perched_hwnd = None
                self.fsm.set_state(PetState.DRAGGED)
                self.say("喵呜！放我下来~", 1200)
            if self._dragging:
                self.move(cur - self._drag_offset)
            event.accept()
            return

        # Hover stroking gesture (real petting without holding mouse button!)
        if event.buttons() == Qt.MouseButton.NoButton and not self._dragging:
            self._handle_hover_stroke(event.position().toPoint())

    def _handle_hover_stroke(self, local_pos: QPoint) -> None:
        # Ignore empty bubble headspace above the cat
        if local_pos.y() < self.height() - self.animator.sprite_px:
            return
        now = time.monotonic()
        if self._last_hover_pos is None or (now - self._last_hover_time) > 0.65:
            self._last_hover_pos = local_pos
            self._last_hover_time = now
            self._stroke_distance = 0.0
            self._stroke_reversals = 0
            self._last_stroke_dx_sign = 0
            return

        dx = local_pos.x() - self._last_hover_pos.x()
        dy = local_pos.y() - self._last_hover_pos.y()
        dist = math.hypot(dx, dy)
        self._last_hover_pos = local_pos
        self._last_hover_time = now

        if dist < 1.5 or dist > 90:
            return

        self._stroke_distance += dist
        if abs(dx) >= 3:
            sign = 1 if dx > 0 else -1
            if self._last_stroke_dx_sign != 0 and sign != self._last_stroke_dx_sign:
                self._stroke_reversals += 1
            self._last_stroke_dx_sign = sign

        # Trigger purring when user strokes back and forth gently across the kitty
        if (
            now >= self._stroke_cooldown_until
            and self._stroke_distance >= 85
            and self._stroke_reversals >= 2
        ):
            self._stroke_cooldown_until = now + 2.6
            self._stroke_distance = 0.0
            self._stroke_reversals = 0
            self.config.affection += 1
            self.config.save()
            self.fsm.set_state(PetState.HAPPY, duration_ms=2200)
            self._spawn_hearts(4)
            self.say(random.choice(STROKE_QUOTES), 2200)

    def leaveEvent(self, event) -> None:
        self._last_hover_pos = None
        self._stroke_distance = 0.0
        self._stroke_reversals = 0

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._left_pressed:
            self._left_pressed = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self._dragging:
                self._dragging = False
                if self.config.perch_windows:
                    cx_phys, feet_phys = self._logical_to_phys(
                        self.x() + self.width() // 2,
                        self.y() + self.height(),
                    )
                    target = find_perch_window_below(
                        self._own_hwnd(), cx_phys, feet_phys, tolerance_px=80
                    )
                    if target is not None and self._can_perch_on_bounds(target):
                        self._attach_to_window(target, announce=False)
                        self.say("稳稳降落在窗口上啦喵♪", 2000)
                        event.accept()
                        return
                self.vy = 0.0
                self.fsm.set_state(PetState.FALL)
            else:
                self.pet_cat()
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.feed_cat()
            event.accept()

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        self._populate_menu(menu)
        menu.exec(event.globalPos())

    # ------------------------------------------------------------------
    # Interactive actions
    # ------------------------------------------------------------------

    def pet_cat(self) -> None:
        was_sleeping = self.fsm.state == PetState.SLEEP
        self.config.affection += 1
        self.config.save()
        self.fsm.set_state(PetState.HAPPY)
        self._spawn_hearts(3)
        if was_sleeping:
            self.say(random.choice(WAKE_QUOTES), 2000)
        else:
            self.say(random.choice(PET_QUOTES), 2200)

    def feed_cat(self) -> None:
        self.config.affection += 2
        self.config.save()
        self.fsm.set_state(PetState.EAT)
        self._spawn_hearts(2)
        self.say(random.choice(EAT_QUOTES), 2600)

    def open_daily_fortune(self) -> None:
        today = today_key()
        fortune = get_daily_fortune(today)
        first_today = self.config.last_fortune_date != today
        if first_today:
            self.config.last_fortune_date = today
            self.config.affection += 2
            self.config.save()
        self.fsm.set_state(PetState.HAPPY, duration_ms=2600)
        self._spawn_hearts(4)
        self.say(f"今日签：{fortune.rank}", 2600)

        if self._fortune_dialog is not None:
            self._fortune_dialog.close()
        self._fortune_dialog = FortuneCardDialog(
            fortune, ribbon_theme=self.config.show_ribbon
        )
        # Position neatly above or next to the kitty inside current screen bounds
        area = self._current_work_area()
        self._fortune_dialog.adjustSize()
        dw = self._fortune_dialog.width()
        dh = self._fortune_dialog.height()
        fx = max(area.left() + 12, min(self.x() + (self.width() - dw) // 2, area.right() - dw - 12))
        fy = self.y() - dh - 10
        if fy < area.top() + 12:
            fy = area.center().y() - dh // 2
        self._fortune_dialog.move(fx, fy)
        self._fortune_dialog.show()
        self._fortune_dialog.raise_()

    def toggle_sleep(self) -> None:
        if self.fsm.state == PetState.SLEEP:
            self.fsm.set_state(PetState.IDLE)
            self.say(random.choice(WAKE_QUOTES), 2000)
        else:
            self.fsm.set_state(PetState.SLEEP, duration_ms=14000)
            self.say("晚安喵… Zzz", 2000)

    def set_scale(self, scale: float) -> None:
        self.config.scale = scale
        self.config.save()
        self.animator.set_scale(scale)
        self._update_geometry_for_scale()
        area = self._current_work_area()
        if self._perched_hwnd is None:
            self.move(
                max(area.left(), min(self.x(), area.right() - self.width() + 1)),
                self._ground_y(area),
            )
        self.update()

    def toggle_ribbon(self, enabled: bool) -> None:
        self.config.show_ribbon = enabled
        self.config.save()
        self.animator.set_ribbon(enabled)
        if enabled:
            self.say("戴上小圆同款粉色蝴蝶结啦♪", 2400)
        else:
            self.say("变回纯黑小猫啦~", 2000)
        self._spawn_hearts(2)
        self.update()

    def toggle_chase_cursor(self, enabled: bool) -> None:
        self.config.chase_cursor = enabled
        self.config.save()
        if enabled:
            self.say("逗猫模式启动！晃晃鼠标来抓我吧喵♪", 2600)
        else:
            if self.fsm.state == PetState.CHASE:
                self.fsm.set_state(PetState.IDLE)
            self.say("呼…歇一会儿喵~", 1800)

    def toggle_perch_windows(self, enabled: bool) -> None:
        self.config.perch_windows = enabled
        self.config.save()
        if not enabled and self._perched_hwnd is not None:
            self._detach_from_window(say_oops=False)
            self.say("回到任务栏上啦~", 1800)
        elif enabled:
            self.say("可以把我拖到软件窗口顶边趴着哦♪", 2400)

    def toggle_always_on_top(self, enabled: bool) -> None:
        self.config.always_on_top = enabled
        self.config.save()
        self._apply_window_flags()

    def toggle_click_through(self, enabled: bool) -> None:
        if enabled == self.config.click_through:
            self._apply_win32_click_through(enabled)
            return
        self.config.click_through = enabled
        # Do not persist click_through=True so restarting never traps the user
        self._apply_win32_click_through(enabled)
        self._sync_tray_menu_state()
        if enabled:
            self.say("鼠标穿透已开启（Ctrl+Alt+P 可关闭）", 2800)
            self.tray.showMessage(
                "桌面黑猫 · 鼠标穿透已开启",
                "按快捷键 Ctrl+Alt+P，或点击右下角托盘小黑猫图标即可随时关闭！",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )
        else:
            self.say("鼠标穿透已关闭，可以继续摸我啦喵~ ♥", 2400)

    def toggle_bubbles(self, enabled: bool) -> None:
        self.config.show_bubbles = enabled
        self.config.save()
        if not enabled:
            self._bubble_text = ""
            self._bubble_ms = 0
        self.update()

    def _save_position(self) -> None:
        self.config.last_x = self.x()
        self.config.save()

    # ------------------------------------------------------------------
    # Menus & System Tray
    # ------------------------------------------------------------------

    def _populate_menu(self, menu: QMenu) -> None:
        menu.clear()

        title = QAction(f"♥ 好感度: {self.config.affection}", menu)
        title.setEnabled(False)
        menu.addAction(title)
        menu.addSeparator()

        menu.addAction("抽今日猫猫运势签 ✨", self.open_daily_fortune)
        menu.addAction("喂小鱼干 🐟", self.feed_cat)
        menu.addAction("摸摸头 🐾", self.pet_cat)
        sleep_label = "叫醒小猫" if self.fsm.state == PetState.SLEEP else "哄它睡觉 💤"
        menu.addAction(sleep_label, self.toggle_sleep)
        menu.addSeparator()

        chase_act = QAction("逗猫模式（追着鼠标跑）", menu, checkable=True)
        chase_act.setChecked(self.config.chase_cursor)
        chase_act.toggled.connect(self.toggle_chase_cursor)
        menu.addAction(chase_act)

        if self._perched_hwnd is not None:
            menu.addAction("跳回任务栏", lambda: self._detach_from_window(say_oops=False))
        else:
            menu.addAction("跳到当前软件窗口顶上", self.hop_onto_active_window)

        perch_act = QAction("允许拖拽趴在窗口顶边", menu, checkable=True)
        perch_act.setChecked(self.config.perch_windows)
        perch_act.toggled.connect(self.toggle_perch_windows)
        menu.addAction(perch_act)
        menu.addSeparator()

        ribbon_act = QAction("戴上小圆粉色蝴蝶结 🎀", menu, checkable=True)
        ribbon_act.setChecked(self.config.show_ribbon)
        ribbon_act.toggled.connect(self.toggle_ribbon)
        menu.addAction(ribbon_act)

        bubble_act = QAction("显示气泡台词", menu, checkable=True)
        bubble_act.setChecked(self.config.show_bubbles)
        bubble_act.toggled.connect(self.toggle_bubbles)
        menu.addAction(bubble_act)

        top_act = QAction("始终置顶", menu, checkable=True)
        top_act.setChecked(self.config.always_on_top)
        top_act.toggled.connect(self.toggle_always_on_top)
        menu.addAction(top_act)

        through_act = QAction("鼠标穿透（Ctrl+Alt+P 开关）", menu, checkable=True)
        through_act.setChecked(self.config.click_through)
        through_act.toggled.connect(self.toggle_click_through)
        menu.addAction(through_act)

        size_menu = menu.addMenu("小猫大小")
        size_group = QActionGroup(size_menu)
        size_group.setExclusive(True)
        for label, val in [
            ("小 (0.75x)", 0.75),
            ("标准 (1.0x)", 1.0),
            ("大 (1.5x)", 1.5),
            ("超大 (2.0x)", 2.0),
        ]:
            act = QAction(label, size_menu, checkable=True)
            act.setChecked(abs(self.config.scale - val) < 0.01)
            act.triggered.connect(lambda checked=False, v=val: self.set_scale(v))
            size_group.addAction(act)
            size_menu.addAction(act)

        menu.addSeparator()
        autostart_act = QAction("开机自启", menu, checkable=True)
        autostart_act.setChecked(is_autostart_enabled())
        autostart_act.toggled.connect(lambda checked: set_autostart(checked))
        menu.addAction(autostart_act)

        menu.addAction("召回到屏幕中央", self.summon_to_center)
        menu.addSeparator()
        menu.addAction("退出", self._quit_app)

    def _setup_tray(self) -> None:
        icon_path = resource_path("assets", "icon.png")
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        self.setWindowIcon(icon)

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("魔法少女小圆风 · 赛璐璐小黑猫（Ctrl+Alt+P 开关鼠标穿透）")
        self.tray.activated.connect(self._on_tray_activated)

        # Persistent top-level tray menu (no parent=self, never cleared in aboutToShow!)
        # Avoids the Windows Qt6 bug where clearing a tray menu inside aboutToShow drops clicks.
        self._tray_menu = QMenu()

        self._tray_unlock_act = QAction("🔓 关闭鼠标穿透（恢复互动）", self._tray_menu)
        self._tray_unlock_act.triggered.connect(lambda: self.toggle_click_through(False))
        self._tray_menu.addAction(self._tray_unlock_act)

        self._tray_affection_act = QAction("♥ 好感度: 0", self._tray_menu)
        self._tray_affection_act.setEnabled(False)
        self._tray_menu.addAction(self._tray_affection_act)
        self._tray_menu.addSeparator()

        self._tray_menu.addAction("抽今日猫猫运势签 ✨", self.open_daily_fortune)
        self._tray_menu.addAction("喂小鱼干 🐟", self.feed_cat)
        self._tray_menu.addAction("摸摸头 🐾", self.pet_cat)
        self._tray_sleep_act = QAction("哄它睡觉 💤", self._tray_menu)
        self._tray_sleep_act.triggered.connect(self.toggle_sleep)
        self._tray_menu.addAction(self._tray_sleep_act)
        self._tray_menu.addSeparator()

        self._tray_chase_act = QAction("逗猫模式（追着鼠标跑）", self._tray_menu, checkable=True)
        self._tray_chase_act.triggered.connect(self.toggle_chase_cursor)
        self._tray_menu.addAction(self._tray_chase_act)

        self._tray_perch_btn = QAction("跳到当前软件窗口顶上", self._tray_menu)
        self._tray_perch_btn.triggered.connect(self._on_tray_perch_btn)
        self._tray_menu.addAction(self._tray_perch_btn)

        self._tray_perch_act = QAction("允许拖拽趴在窗口顶边", self._tray_menu, checkable=True)
        self._tray_perch_act.triggered.connect(self.toggle_perch_windows)
        self._tray_menu.addAction(self._tray_perch_act)
        self._tray_menu.addSeparator()

        self._tray_ribbon_act = QAction("戴上小圆粉色蝴蝶结 🎀", self._tray_menu, checkable=True)
        self._tray_ribbon_act.triggered.connect(self.toggle_ribbon)
        self._tray_menu.addAction(self._tray_ribbon_act)

        self._tray_bubble_act = QAction("显示气泡台词", self._tray_menu, checkable=True)
        self._tray_bubble_act.triggered.connect(self.toggle_bubbles)
        self._tray_menu.addAction(self._tray_bubble_act)

        self._tray_top_act = QAction("始终置顶", self._tray_menu, checkable=True)
        self._tray_top_act.triggered.connect(self.toggle_always_on_top)
        self._tray_menu.addAction(self._tray_top_act)

        self._tray_through_act = QAction("鼠标穿透（Ctrl+Alt+P 开关）", self._tray_menu, checkable=True)
        self._tray_through_act.triggered.connect(self.toggle_click_through)
        self._tray_menu.addAction(self._tray_through_act)

        size_menu = self._tray_menu.addMenu("小猫大小")
        self._tray_size_actions: list[tuple[float, QAction]] = []
        size_group = QActionGroup(size_menu)
        size_group.setExclusive(True)
        for label, val in [
            ("小 (0.75x)", 0.75),
            ("标准 (1.0x)", 1.0),
            ("大 (1.5x)", 1.5),
            ("超大 (2.0x)", 2.0),
        ]:
            act = QAction(label, size_menu, checkable=True)
            act.triggered.connect(lambda checked=False, v=val: self.set_scale(v))
            size_group.addAction(act)
            size_menu.addAction(act)
            self._tray_size_actions.append((val, act))

        self._tray_menu.addSeparator()
        self._tray_autostart_act = QAction("开机自启", self._tray_menu, checkable=True)
        self._tray_autostart_act.triggered.connect(lambda checked: set_autostart(checked))
        self._tray_menu.addAction(self._tray_autostart_act)

        self._tray_menu.addAction("召回到屏幕中央", self.summon_to_center)
        self._tray_menu.addSeparator()
        self._tray_menu.addAction("退出", self._quit_app)

        self._tray_menu.aboutToShow.connect(self._sync_tray_menu_state)
        self._sync_tray_menu_state()
        self.tray.setContextMenu(self._tray_menu)
        self.tray.show()

    def _on_tray_perch_btn(self) -> None:
        if self._perched_hwnd is not None:
            self._detach_from_window(say_oops=False)
        else:
            self.hop_onto_active_window()

    def _sync_tray_menu_state(self) -> None:
        self._tray_unlock_act.setVisible(self.config.click_through)
        self._tray_affection_act.setText(f"♥ 好感度: {self.config.affection}")
        self._tray_sleep_act.setText("叫醒小猫" if self.fsm.state == PetState.SLEEP else "哄它睡觉 💤")
        self._tray_chase_act.setChecked(self.config.chase_cursor)
        self._tray_perch_btn.setText("跳回任务栏" if self._perched_hwnd is not None else "跳到当前软件窗口顶上")
        self._tray_perch_act.setChecked(self.config.perch_windows)
        self._tray_ribbon_act.setChecked(self.config.show_ribbon)
        self._tray_bubble_act.setChecked(self.config.show_bubbles)
        self._tray_top_act.setChecked(self.config.always_on_top)
        self._tray_through_act.setChecked(self.config.click_through)
        self._tray_autostart_act.setChecked(is_autostart_enabled())
        for val, act in self._tray_size_actions:
            act.setChecked(abs(self.config.scale - val) < 0.01)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.config.click_through:
                # One-click escape from click-through mode!
                self.toggle_click_through(False)
            else:
                self.summon_to_center()

    def _quit_app(self) -> None:
        if getattr(self, "_hotkey_registered", False):
            user32.UnregisterHotKey(None, HOTKEY_CLICK_THROUGH_ID)
            self._hotkey_registered = False
        self._save_position()
        if self._fortune_dialog is not None:
            self._fortune_dialog.close()
        self.tray.hide()
        QApplication.quit()
