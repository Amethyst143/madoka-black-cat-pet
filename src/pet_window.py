"""Main transparent desktop pet window, physics, bubbles, and Windows tray integration."""

from __future__ import annotations

import random
import sys
import winreg

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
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
from src.resources import APP_NAME, resource_path
from src.state_machine import PetState, PetStateMachine

TICK_MS = 33  # ~30 FPS
BUBBLE_HEADSPACE = 44
DRAG_THRESHOLD_PX = 5

PET_QUOTES = [
    "喵~ ♥",
    "呼噜呼噜…",
    "摸摸头真舒服喵",
    "才不是丘比呢喵！",
    "今天也要元气满满喵♪",
    "蹭蹭你~",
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

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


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
    """Frameless, pixel-crisp, translucent Windows desktop pet window."""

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
        self.gravity: float = 1.15
        self.walk_speed: float = 2.2

        # Pointer / drag state
        self._left_pressed = False
        self._dragging = False
        self._press_global = QPoint()
        self._drag_offset = QPoint()

        # Floating speech bubble state
        self._bubble_text: str = ""
        self._bubble_ms: int = 0

        self._apply_window_flags(initial=True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._update_geometry_for_scale()
        self._place_initial_position()
        self._setup_tray()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(TICK_MS)

        self.say("喵~ 我来陪你啦♪", 2800)

    # ------------------------------------------------------------------
    # Window flags, sizing, and multi-monitor screen helpers
    # ------------------------------------------------------------------

    def _apply_window_flags(self, initial: bool = False) -> None:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self.config.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if self.config.click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        self.setWindowFlags(flags)
        if not initial:
            self.show()

    def _current_work_area(self) -> QRect:
        center = self.frameGeometry().center()
        screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _ground_y(self, work_area: QRect | None = None) -> int:
        area = work_area or self._current_work_area()
        return area.bottom() - self.height() + 1

    def _update_geometry_for_scale(self) -> None:
        sprite = self.animator.sprite_px
        width = max(sprite, 184)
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
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.vy = 0.0
        self.fsm.set_state(PetState.IDLE)
        self.move(area.center().x() - self.width() // 2, self._ground_y(area))
        self.say("喵！我回来啦~", 2200)
        self.show()
        self.raise_()

    # ------------------------------------------------------------------
    # Speech bubble helper
    # ------------------------------------------------------------------

    def say(self, text: str, duration_ms: int = 2400) -> None:
        if not self.config.show_bubbles:
            return
        self._bubble_text = text
        self._bubble_ms = duration_ms
        self.update()

    # ------------------------------------------------------------------
    # Main 30 FPS game loop
    # ------------------------------------------------------------------

    def _on_tick(self) -> None:
        # Advance FSM & animations
        self.fsm.update(TICK_MS)
        self.animator.set_animation(self.fsm.animation_name)
        self.animator.advance(TICK_MS)

        if self._bubble_ms > 0:
            self._bubble_ms = max(0, self._bubble_ms - TICK_MS)
            if self._bubble_ms == 0:
                self._bubble_text = ""

        area = self._current_work_area()
        gy = self._ground_y(area)

        if self.fsm.state == PetState.WALK:
            step = int(round(self.walk_speed * self.config.scale)) or 1
            nx = self.x() + step * self.fsm.direction
            min_x = area.left()
            max_x = area.right() - self.width() + 1
            if nx <= min_x:
                nx = min_x
                self.fsm.direction = 1
            elif nx >= max_x:
                nx = max_x
                self.fsm.direction = -1
            self.move(nx, gy)

        elif self.fsm.state == PetState.FALL:
            self.vy += self.gravity
            ny = int(round(self.y() + self.vy))
            if ny >= gy:
                self.move(self.x(), gy)
                self.vy = 0.0
                self.fsm.set_state(PetState.IDLE)
                self._save_position()
            else:
                self.move(self.x(), ny)

        elif self.fsm.state != PetState.DRAGGED:
            # Keep paws snug on the taskbar if resolution/taskbar height changed
            if abs(self.y() - gy) > 2:
                self.move(self.x(), gy)

        self.update()

    # ------------------------------------------------------------------
    # Rendering (pixel-sharp sprite + optional pixel-styled speech bubble)
    # ------------------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

        pm = self.animator.current_pixmap(self.fsm.direction)
        sprite_x = (self.width() - pm.width()) // 2
        sprite_y = self.height() - pm.height()
        painter.drawPixmap(sprite_x, sprite_y, pm)

        if self._bubble_text and self.config.show_bubbles:
            self._draw_bubble(painter, sprite_y)

    def _draw_bubble(self, painter: QPainter, sprite_top_y: int) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont("Microsoft YaHei UI", 9, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(self._bubble_text)
        text_h = fm.height()

        pad_x = 10
        pad_y = 5
        bw = min(self.width() - 4, text_w + pad_x * 2)
        bh = text_h + pad_y * 2
        bx = (self.width() - bw) // 2
        by = max(2, sprite_top_y - bh - 4)

        # Fade out smoothly in the last 350ms
        alpha = 240 if self._bubble_ms > 350 else int(240 * (self._bubble_ms / 350.0))
        bg = QColor(24, 22, 36, alpha)
        border = QColor(255, 134, 184, alpha) if self.config.show_ribbon else QColor(255, 214, 72, alpha)
        text_color = QColor(255, 250, 244, alpha)

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.5))
        painter.drawRoundedRect(bx, by, bw, bh, 8, 8)

        painter.setPen(text_color)
        painter.drawText(
            QRect(bx, by, bw, bh),
            Qt.AlignmentFlag.AlignCenter,
            self._bubble_text,
        )

    # ------------------------------------------------------------------
    # Mouse interaction (pet / feed / drag / context menu)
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
                self.fsm.set_state(PetState.DRAGGED)
                self.say("喵呜！放我下来~", 1200)
            if self._dragging:
                self.move(cur - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._left_pressed:
            self._left_pressed = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self._dragging:
                self._dragging = False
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
    # Actions
    # ------------------------------------------------------------------

    def pet_cat(self) -> None:
        was_sleeping = self.fsm.state == PetState.SLEEP
        self.config.affection += 1
        self.config.save()
        self.fsm.set_state(PetState.HAPPY)
        if was_sleeping:
            self.say(random.choice(WAKE_QUOTES), 2000)
        else:
            self.say(random.choice(PET_QUOTES), 2200)

    def feed_cat(self) -> None:
        self.config.affection += 2
        self.config.save()
        self.fsm.set_state(PetState.EAT)
        self.say(random.choice(EAT_QUOTES), 2600)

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
            self.say("小圆同款粉色蝴蝶结♪", 2200)
        else:
            self.say("变回纯黑小猫啦~", 2000)
        self.update()

    def toggle_always_on_top(self, enabled: bool) -> None:
        self.config.always_on_top = enabled
        self.config.save()
        self._apply_window_flags()

    def toggle_click_through(self, enabled: bool) -> None:
        self.config.click_through = enabled
        self.config.save()
        self._apply_window_flags()
        if enabled:
            self.tray.showMessage(
                "桌面黑猫 · 鼠标穿透已开启",
                "鼠标点击现在会穿透小猫，右键托盘图标可随时关闭。",
                QSystemTrayIcon.MessageIcon.Information,
                2800,
            )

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

        menu.addAction("喂小鱼干", self.feed_cat)
        menu.addAction("摸摸头", self.pet_cat)
        sleep_label = "叫醒小猫" if self.fsm.state == PetState.SLEEP else "哄它睡觉"
        menu.addAction(sleep_label, self.toggle_sleep)
        menu.addSeparator()

        ribbon_act = QAction("戴上小圆粉色蝴蝶结", menu, checkable=True)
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

        through_act = QAction("鼠标穿透（工作不误触）", menu, checkable=True)
        through_act.setChecked(self.config.click_through)
        through_act.toggled.connect(self.toggle_click_through)
        menu.addAction(through_act)

        size_menu = menu.addMenu("小猫大小")
        size_group = QActionGroup(size_menu)
        size_group.setExclusive(True)
        for label, val in [("小 (0.75x)", 0.75), ("标准 (1.0x)", 1.0), ("大 (1.5x)", 1.5), ("超大 (2.0x)", 2.0)]:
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
        self.tray.setToolTip("魔法少女小圆风 · 像素小黑猫")
        self.tray.activated.connect(self._on_tray_activated)

        tray_menu = QMenu(self)
        tray_menu.aboutToShow.connect(lambda: self._populate_menu(tray_menu))
        self.tray.setContextMenu(tray_menu)
        self.tray.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.summon_to_center()

    def _quit_app(self) -> None:
        self._save_position()
        self.tray.hide()
        QApplication.quit()
