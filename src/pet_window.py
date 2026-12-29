"""Cross-platform (macOS & Windows) PySide6 desktop pet window with v3.0 bubble menu, kitten voice, stretch & liquid perch."""

from __future__ import annotations

import math
import random
import sys
import time
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import (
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
from src.bubble_menu import BubbleMenuWindow
from src.config import PetConfig
from src.evolution_dialog import EvolutionCardDialog
from src.fortune import (
    get_daily_fortune,
    get_periodic_care_quote,
    get_time_greeting,
    today_key,
)
from src.fortune_dialog import FortuneCardDialog
from src.kitten_voice import KittenVoice
from src.resources import resource_path
from src.state_machine import PetState, PetStateMachine
from src.window_tracker import (
    WindowBounds,
    find_perch_window_below,
    get_topmost_perch_target,
    get_window_bounds,
)

TICK_MS = 16  # 60 FPS smooth loop
BUBBLE_HEADSPACE = 48
DRAG_THRESHOLD_PX = 5

PET_QUOTES = ["喵~ ♥", "呼噜呼噜…", "摸摸头真舒服喵", "才不是丘比呢喵！", "蹭蹭你~"]
STROKE_QUOTES = ["呼噜呼噜…好舒服喵 ♥", "再多摸摸我嘛~ ♥", "咪呜…要融化啦♪"]
CHASE_CATCH_QUOTES = ["抓到你啦喵！♥", "蹭蹭你的鼠标~", "逮住啦！再来玩嘛♪"]
EAT_QUOTES = ["小鱼干真好吃♪", "嚼嚼嚼…喵！", "幸福的味道 ♥", "还要一条小鱼干~"]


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


class BlackCatPetWindow(QWidget):
    """Frameless cel-shaded translucent desktop pet window (macOS & Windows)."""

    def __init__(self) -> None:
        super().__init__()
        self.config = PetConfig.load()
        self.fsm = PetStateMachine()
        self.fsm.buffalo_mode = self.config.selected_stage == 3
        self.voice = KittenVoice(enabled=self.config.sound_enabled, stage=self.config.selected_stage)
        self.animator = CatAnimator(
            scale=self.config.scale,
            show_ribbon=self.config.show_ribbon,
            stage=self.config.selected_stage,
        )

        self._vx = 0.0
        self._vy = 0.0
        self._walk_phase = 0.0
        self._breath_phase = 0.0
        self._last_tick = time.monotonic()

        self._left_pressed = False
        self._dragging = False
        self._press_global = QPoint()
        self._drag_offset = QPoint()

        self._last_hover_pos: QPoint | None = None
        self._last_hover_time = 0.0
        self._stroke_distance = 0.0
        self._stroke_reversals = 0
        self._last_stroke_dx_sign = 0
        self._stroke_cooldown_until = 0.0
        self._chase_catch_cooldown_until = 0.0

        self._perched_hwnd: int | None = None
        self._perch_rel_x = 0
        self._free_perch = False  # macOS liquid-perch lounging anywhere
        self._last_care_check = time.monotonic()

        self._bubble_text = ""
        self._bubble_ms = 0
        self._particles: list[FloatingParticle] = []
        self._bubble_menu: BubbleMenuWindow | None = None
        self._fortune_dialog: FortuneCardDialog | None = None
        self._evolution_dialog: EvolutionCardDialog | None = None

        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        if sys.platform != "darwin":
            flags |= Qt.WindowType.Tool
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self._update_geometry_for_scale()
        self._place_initial_position()
        self._setup_tray()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(TICK_MS)

        self.say(get_time_greeting(), 3400)

    @property
    def _is_buffalo(self) -> bool:
        return self.config.selected_stage == 3

    def _run_with_buffalo_delay(self, fn) -> None:
        if not self._is_buffalo:
            fn()
            return
        self.say("……？", 750)
        QTimer.singleShot(580, fn)

    @property
    def is_sleeping(self) -> bool:
        return self.fsm.state == PetState.SLEEP

    @property
    def is_perched(self) -> bool:
        return self._perched_hwnd is not None or self._free_perch or self.fsm.state == PetState.PERCH

    def _current_screen(self):
        return QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()

    def _current_work_area(self) -> QRect:
        return self._current_screen().availableGeometry()

    def _ground_y(self, work_area: QRect | None = None) -> int:
        area = work_area or self._current_work_area()
        return area.bottom() - self.height() + 1

    def _update_geometry_for_scale(self) -> None:
        eff = self.config.scale * self.animator.stage_scale_factor
        w = max(int(round(176 * eff)) + 24, 260)
        h = int(round(140 * eff)) + BUBBLE_HEADSPACE + 10
        old_bottom = self.y() + self.height()
        old_cx = self.x() + self.width() // 2
        self.setFixedSize(w, h)
        if old_bottom > 0 and self.isVisible():
            self.move(old_cx - w // 2, old_bottom - h)

    def _place_initial_position(self) -> None:
        area = QGuiApplication.primaryScreen().availableGeometry()
        if self.config.last_x is not None:
            x = max(area.left(), min(self.config.last_x, area.right() - self.width()))
        else:
            x = area.center().x() - self.width() // 2
        self.move(x, self._ground_y(area))

    def summon_to_center(self) -> None:
        self._perched_hwnd = None
        self._free_perch = False
        self._vy = 0.0
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.fsm.set_state(PetState.IDLE)
        self.move(area.center().x() - self.width() // 2, self._ground_y(area))
        self.voice.play_pet()
        self.say("喵！我回来啦~", 2200)
        self.show()
        self.raise_()

    def say(self, text: str, duration_ms: int = 2400) -> None:
        if not self.config.show_bubbles:
            return
        self._bubble_text = text
        self._bubble_ms = duration_ms
        self.update()

    def _spawn_hearts(self, count: int = 3) -> None:
        cx = self.width() / 2.0
        top_y = self.height() - self.animator.sprite_height + 22
        palette = [QColor(255, 118, 174), QColor(255, 166, 204), QColor(255, 214, 78)]
        symbols = ["♥", "♥", "♪", "✦"]
        for _ in range(count):
            self._particles.append(
                FloatingParticle(
                    x=cx + random.uniform(-34, 34),
                    y=top_y + random.uniform(-6, 12),
                    vx=random.uniform(-24.0, 24.0),
                    vy=random.uniform(-48.0, -28.0),
                    text=random.choice(symbols),
                    color=random.choice(palette),
                    life_ms=900,
                    max_life_ms=900,
                )
            )

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = max(0.004, min(0.05, now - self._last_tick))
        self._last_tick = now
        dt_ms = int(round(dt * 1000))
        self._breath_phase += dt * 2.5

        # Update particles
        alive = []
        for p in self._particles:
            p.life_ms -= dt_ms
            if p.life_ms > 0:
                p.x += p.vx * dt
                p.y += p.vy * dt
                alive.append(p)
        self._particles = alive

        if self._bubble_ms > 0:
            self._bubble_ms = max(0, self._bubble_ms - dt_ms)
            if self._bubble_ms == 0:
                self._bubble_text = ""

        if now - self._last_care_check > 720 and self.fsm.state in (PetState.IDLE, PetState.PERCH):
            self._last_care_check = now
            care = get_periodic_care_quote()
            if care:
                self.say(care, 3200)

        area = self._current_work_area()
        surface_left = area.left()
        surface_right = area.right() - self.width() + 1
        surface_y = self._ground_y(area)

        if self._perched_hwnd is not None and self.fsm.state != PetState.DRAGGED:
            bounds = get_window_bounds(self._perched_hwnd, int(self.winId()))
            if bounds is None:
                self._perched_hwnd = None
                self.fsm.set_state(PetState.FALL)
            else:
                dpr = float(self._current_screen().devicePixelRatio() or 1.0)
                lx = int(round(bounds.left / dpr))
                rx = int(round(bounds.right / dpr))
                ly = int(round(bounds.top / dpr))
                dangle = int(round(120 * self.config.scale * self.animator.stage_scale_factor * 0.25))
                surface_left = lx
                surface_right = max(lx, rx - self.width())
                surface_y = max(area.top() - BUBBLE_HEADSPACE + 4, ly - self.height() + dangle)
                if self.fsm.state not in (PetState.WALK, PetState.CHASE):
                    ex = max(surface_left, min(lx + self._perch_rel_x, surface_right))
                    self.move(ex, surface_y)

        if (
            self.config.chase_cursor
            and self.fsm.state not in (PetState.DRAGGED, PetState.FALL, PetState.EAT, PetState.HAPPY, PetState.STRETCH)
        ):
            self._tick_chase(surface_left, surface_right, surface_y, now, dt)
        else:
            if self.fsm.state == PetState.CHASE:
                self.fsm.set_state(PetState.PERCH if self.is_perched else PetState.IDLE)
            self.fsm.update(dt_ms)

        self.animator.set_animation(self.fsm.animation_name)
        self.animator.advance(dt_ms)

        if self.fsm.state == PetState.WALK:
            speed_mult = 0.42 if self._is_buffalo else 1.0
            target_vx = 76.0 * speed_mult * self.config.scale * self.fsm.direction
            self._vx += (target_vx - self._vx) * min(1.0, dt * (5.0 if self._is_buffalo else 12.0))
            nx = int(round(self.x() + self._vx * dt))
            if nx <= surface_left:
                nx = surface_left
                self.fsm.direction = 1
            elif nx >= surface_right:
                nx = surface_right
                self.fsm.direction = -1
            self.move(nx, surface_y)
            self._walk_phase += dt * (5.2 if self._is_buffalo else 10.5)
        elif self.fsm.state == PetState.FALL:
            self._vy += 1280.0 * dt
            ny = int(round(self.y() + self._vy * dt))
            gy = self._ground_y(area)
            if ny >= gy:
                self.move(self.x(), gy)
                self._vy = 0.0
                self.fsm.set_state(PetState.IDLE)
                self._save_position()
            else:
                self.move(self.x(), ny)
        elif self.fsm.state not in (PetState.DRAGGED, PetState.CHASE) and not self._free_perch:
            if abs(self.y() - surface_y) > 2:
                self.move(self.x(), surface_y)

        self.update()

    def _tick_chase(self, s_left: int, s_right: int, s_y: int, now: float, dt: float) -> None:
        cur = QCursor.pos()
        cx = self.x() + self.width() // 2
        cy = self.y() + self.height() - self.animator.sprite_height // 2
        dx = cur.x() - cx
        dy = cur.y() - cy

        if abs(dx) < 38 and abs(dy) < self.animator.sprite_height * 0.72:
            if now >= self._chase_catch_cooldown_until:
                self._chase_catch_cooldown_until = now + 3.2
                self.fsm.set_state(PetState.HAPPY, duration_ms=1400)
                self._spawn_hearts(3)
                self.voice.play_playful()
                self.say(random.choice(CHASE_CATCH_QUOTES), 1800)
            else:
                self.fsm.set_state(PetState.PERCH if self.is_perched else PetState.IDLE, duration_ms=800)
            return

        threshold = 26 if self.fsm.state == PetState.CHASE else 44
        if abs(dx) > threshold:
            self._free_perch = False
            self.fsm.state = PetState.CHASE
            self.fsm.direction = 1 if dx > 0 else -1
            chase_mult = 0.38 if self._is_buffalo else 1.0
            target_vx = 148.0 * chase_mult * self.config.scale * self.fsm.direction
            self._vx += (target_vx - self._vx) * min(1.0, dt * (4.5 if self._is_buffalo else 10.0))
            nx = max(s_left, min(int(round(self.x() + self._vx * dt)), s_right))
            self.move(nx, s_y)
            self._walk_phase += dt * (5.2 if self._is_buffalo else 10.5)
        elif self.fsm.state == PetState.CHASE:
            self._vx = 0.0
            self.fsm.set_state(PetState.IDLE, duration_ms=1500)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        allow_flip = self.fsm.state in (PetState.WALK, PetState.CHASE)
        pm = self.animator.current_pixmap(self.fsm.direction if allow_flip else 1)
        hop_y = 0
        if self.fsm.state == PetState.WALK:
            hop_y = -int(round(abs(math.sin(self._walk_phase)) * 2.5 * self.config.scale))
        elif self.fsm.state == PetState.CHASE:
            hop_y = -int(round(abs(math.sin(self._walk_phase)) * 3.5 * self.config.scale))

        sx = (self.width() - pm.width()) // 2
        sy = self.height() - pm.height() + hop_y
        painter.drawPixmap(sx, sy, pm)

        if self._particles:
            painter.setFont(QFont("Apple Symbols" if sys.platform == "darwin" else "Segoe UI Symbol", 13, QFont.Weight.Bold))
            for p in self._particles:
                alpha = max(0, min(255, int(255 * (p.life_ms / p.max_life_ms))))
                painter.setPen(QColor(p.color.red(), p.color.green(), p.color.blue(), alpha))
                painter.drawText(int(p.x), int(p.y), p.text)

        if self._bubble_text and self.config.show_bubbles:
            self._draw_bubble(painter, sy)

    def _draw_bubble(self, painter: QPainter, sprite_top_y: int) -> None:
        font = QFont("PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei UI", 10, QFont.Weight.DemiBold)
        painter.setFont(font)
        fm = QFontMetrics(font)
        bw = min(self.width() - 6, fm.horizontalAdvance(self._bubble_text) + 22)
        bh = fm.height() + 10
        bx = (self.width() - bw) // 2
        min_by = max(2, self._current_work_area().top() - self.y() + 4)
        by = max(min_by, sprite_top_y - bh - 5)

        alpha = 242 if self._bubble_ms > 350 else int(242 * (self._bubble_ms / 350.0))
        border = QColor(255, 134, 184, alpha) if self.config.show_ribbon else QColor(255, 214, 72, alpha)
        painter.setBrush(QColor(26, 24, 40, alpha))
        painter.setPen(QPen(border, 1.6))
        painter.drawRoundedRect(bx, by, bw, bh, 10, 10)
        painter.setPen(QColor(255, 250, 244, alpha))
        painter.drawText(QRect(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, self._bubble_text)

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
                self._free_perch = False
                self.fsm.set_state(PetState.DRAGGED)
                self.voice.play_playful()
                self.say("喵呜！放我下来~", 1200)
            if self._dragging:
                self.move(cur - self._drag_offset)
            event.accept()
            return

        if event.buttons() == Qt.MouseButton.NoButton and not self._dragging:
            self._handle_hover_stroke(event.position().toPoint())

    def _handle_hover_stroke(self, pos: QPoint) -> None:
        if pos.y() < self.height() - self.animator.sprite_height:
            return
        now = time.monotonic()
        if self._last_hover_pos is None or (now - self._last_hover_time) > 0.65:
            self._last_hover_pos = pos
            self._last_hover_time = now
            self._stroke_distance = 0.0
            self._stroke_reversals = 0
            self._last_stroke_dx_sign = 0
            return
        dx = pos.x() - self._last_hover_pos.x()
        dy = pos.y() - self._last_hover_pos.y()
        dist = math.hypot(dx, dy)
        self._last_hover_pos = pos
        self._last_hover_time = now
        if dist < 1.5 or dist > 90:
            return
        self._stroke_distance += dist
        if abs(dx) >= 3:
            sign = 1 if dx > 0 else -1
            if self._last_stroke_dx_sign != 0 and sign != self._last_stroke_dx_sign:
                self._stroke_reversals += 1
            self._last_stroke_dx_sign = sign
        if now >= self._stroke_cooldown_until and self._stroke_distance >= 85 and self._stroke_reversals >= 2:
            self._stroke_cooldown_until = now + (3.6 if self._is_buffalo else 2.6)
            self._stroke_distance = 0.0
            self._stroke_reversals = 0

            def _do_stroke() -> None:
                if not self._add_affection(1):
                    if not self.is_perched:
                        self.fsm.set_state(PetState.HAPPY, duration_ms=3200 if self._is_buffalo else 2200)
                    self._spawn_hearts(4)
                    self.voice.play_purr()
                    quotes = (
                        ["……嗯？（慢半拍）呼……好舒服哞 ♥", "慢慢摸……我不急……哞~~~"]
                        if self._is_buffalo
                        else (
                            ["呼噜呼噜…本虎勉强让你rua一会儿 ♥", "咕噜噜…好舒服嗷呜♪"]
                            if self.config.selected_stage == 2
                            else STROKE_QUOTES
                        )
                    )
                    self.say(random.choice(quotes), 2600)

            self._run_with_buffalo_delay(_do_stroke)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._left_pressed:
            self._left_pressed = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self._dragging:
                self._dragging = False
                if sys.platform == "darwin":
                    # On macOS, if dropped high on screen, melt cutely in liquid-perch pose right there!
                    area = self._current_work_area()
                    if self.y() < self._ground_y(area) - 90:
                        self._free_perch = True
                        self.fsm.set_state(PetState.PERCH)
                        self.voice.play_sleepy()
                        self.say("软乎乎地融化趴在这里啦~", 2200)
                        event.accept()
                        return
                self._vy = 0.0
                self.fsm.set_state(PetState.FALL)
            else:
                self.pet_cat()
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.feed_cat()
            event.accept()

    def contextMenuEvent(self, event) -> None:
        self.open_bubble_menu(False)

    def open_bubble_menu(self, open_more: bool = False) -> None:
        if self._bubble_menu is not None:
            self._bubble_menu.close()
        self._bubble_menu = BubbleMenuWindow(self, open_more=open_more)
        self._bubble_menu.show()
        self._bubble_menu.activateWindow()

    def _add_affection(self, delta: int) -> bool:
        self.config.affection += delta
        unlocked_now = PetConfig.stage_for_affection(self.config.affection)
        if unlocked_now > self.config.max_unlocked_stage:
            self.config.max_unlocked_stage = unlocked_now
            self.config.selected_stage = unlocked_now
            self.config.save()

            self.animator.set_stage(unlocked_now)
            self.voice.stage = unlocked_now
            self.fsm.buffalo_mode = unlocked_now == 3
            self._update_geometry_for_scale()
            area = self._current_work_area()
            if not self.is_perched:
                self.move(max(area.left(), min(self.x(), area.right() - self.width() + 1)), self._ground_y(area))
                self.fsm.set_state(PetState.HAPPY, duration_ms=3400)
            self._spawn_hearts(12)
            self.voice.play_evolve_fanfare()
            self.say(
                "哞~~~~！！进化成憨憨黑水牛啦！！✨"
                if unlocked_now == 3
                else ("嗷呜！！进化成奶凶黑色大老虎啦！！✨" if unlocked_now == 2 else "喵呜！！小黑猫长成优雅大黑猫啦！！✨"),
                3800,
            )
            self._show_evolution_dialog(unlocked_now)
            self.update()
            return True
        self.config.save()
        return False

    def _show_evolution_dialog(self, new_stage: int) -> None:
        if self._evolution_dialog is not None:
            self._evolution_dialog.close()
        pm = self.animator.get_idle_preview(new_stage, self.config.show_ribbon)
        self._evolution_dialog = EvolutionCardDialog(new_stage, pm, ribbon_theme=self.config.show_ribbon)
        area = self._current_work_area()
        self._evolution_dialog.adjustSize()
        dw, dh = self._evolution_dialog.width(), self._evolution_dialog.height()
        fx = max(area.left() + 12, min(self.x() + (self.width() - dw) // 2, area.right() - dw - 12))
        fy = self.y() - dh - 10
        if fy < area.top() + 12:
            fy = area.center().y() - dh // 2
        self._evolution_dialog.move(fx, fy)
        self._evolution_dialog.show()
        self._evolution_dialog.raise_()

    def set_stage(self, stage: int) -> None:
        stage = max(0, min(self.config.max_unlocked_stage, stage))
        self.config.selected_stage = stage
        self.config.save()
        self.animator.set_stage(stage)
        self.voice.stage = stage
        self.fsm.buffalo_mode = stage == 3
        self._update_geometry_for_scale()
        area = self._current_work_area()
        if not self.is_perched:
            self.move(max(area.left(), min(self.x(), area.right() - self.width() + 1)), self._ground_y(area))
        self._spawn_hearts(5)
        self.voice.play_pet()
        if stage == 0:
            self.say("变回软萌小黑猫啦~ 怀念小时候喵 ♥", 2400)
        elif stage == 1:
            self.say("优雅大黑猫闪亮登场喵♪", 2400)
        elif stage == 2:
            self.say("嗷呜！奶凶黑老虎出动啦！", 2400)
        else:
            if not self.is_perched:
                self.fsm.set_state(PetState.EAT, duration_ms=7200)
            self.say("哞~~~~ 慢悠悠地来吃口草啦……", 3200)
        self.update()

    def pet_cat(self) -> None:
        was_sleeping = self.fsm.state == PetState.SLEEP

        def _do_pet() -> None:
            if self._add_affection(1):
                return
            self._spawn_hearts(3)
            if was_sleeping:
                if not self.is_perched:
                    self.fsm.set_state(PetState.EAT if self._is_buffalo else PetState.STRETCH, duration_ms=6500 if self._is_buffalo else 1720)
                self.voice.play_sleepy()
                self.say(
                    random.choice(["哞……睡醒了……先吃口草……", "……嗯？天亮了吗……哞~"])
                    if self._is_buffalo
                    else "唔喵…伸个大懒腰~♪",
                    2600,
                )
            else:
                if not self.is_perched:
                    self.fsm.set_state(PetState.HAPPY, duration_ms=3200 if self._is_buffalo else 2300)
                self.voice.play_pet()
                quotes = (
                    ["哞……（慢半拍才反应过来）", "……嗯？哦，在摸我呀，哞~ ♥", "慢点……让我先咽下这口草……", "哞~~~~ 不急，慢慢来 ♥"]
                    if self._is_buffalo
                    else (
                        ["嗷呜~ ♥", "本大王勉强让你摸一下！", "呼噜噜…虎头也要摸摸♪", "才不是大猫咪呢嗷呜！"]
                        if self.config.selected_stage == 2
                        else PET_QUOTES
                    )
                )
                self.say(random.choice(quotes), 2800 if self._is_buffalo else 2200)

        self._run_with_buffalo_delay(_do_pet)

    def feed_cat(self) -> None:
        def _do_feed() -> None:
            if self._add_affection(2):
                return
            if not self.is_perched:
                self.fsm.set_state(PetState.EAT, duration_ms=6800 if self._is_buffalo else 3100)
            self._spawn_hearts(2)
            self.voice.play_eat()
            quotes = (
                ["唔……新鲜青草……慢慢嚼……", "吧唧…吧唧…真香啊哞♪", "吃一口草，歇三秒……哞 ♥"]
                if self._is_buffalo
                else (
                    ["嗷呜！大鱼干真香♪", "嚼嚼嚼…虎虎还要吃！", "幸福的味道 ♥"]
                    if self.config.selected_stage == 2
                    else EAT_QUOTES
                )
            )
            self.say(random.choice(quotes), 2900 if self._is_buffalo else 2600)

        self._run_with_buffalo_delay(_do_feed)

    def feed_and_pet_combo(self) -> None:
        def _do_combo() -> None:
            if self._add_affection(2):
                return
            if not self.is_perched:
                self.fsm.set_state(PetState.EAT, duration_ms=7200 if self._is_buffalo else 3100)
            self._spawn_hearts(4)
            self.voice.play_eat()
            self.say(
                "一边慢慢吃草一边被摸头……哞~~~~ ♥"
                if self._is_buffalo
                else (
                    "一边啃鱼干一边被摸头，本虎很满意 ♥"
                    if self.config.selected_stage == 2
                    else "一边吃小鱼干一边被摸头好幸福喵 ♥"
                ),
                2900 if self._is_buffalo else 2600,
            )

        self._run_with_buffalo_delay(_do_combo)

    def toggle_perch_pose(self) -> None:
        if self.is_perched:
            self._perched_hwnd = None
            self._free_perch = False
            self._vy = -120.0
            self.fsm.set_state(PetState.FALL)
            self.voice.play_playful()
            self.say("跳回底部啦~", 1600)
            return

        if sys.platform == "win32":
            target = get_topmost_perch_target(int(self.winId()))
            if target is not None:
                dpr = float(self._current_screen().devicePixelRatio() or 1.0)
                lx = int(round(target.left / dpr))
                rx = int(round(target.right / dpr))
                ly = int(round(target.top / dpr))
                self._perched_hwnd = target.hwnd
                tx = max(lx, min(lx + (rx - lx) // 3 - self.width() // 2, max(lx, rx - self.width())))
                self._perch_rel_x = tx - lx
                dangle = int(round(120 * self.config.scale * self.animator.stage_scale_factor * 0.25))
                self.move(tx, max(self._current_work_area().top() - BUBBLE_HEADSPACE + 4, ly - self.height() + dangle))
                self.fsm.set_state(PetState.PERCH)
                self.voice.play_sleepy()
                self.say("像水一样融化趴在窗口上啦~", 2400)
                return

        # macOS (or no non-fullscreen window): melt cutely into liquid-cat lounging pose!
        self._free_perch = True
        self.fsm.set_state(PetState.PERCH)
        self.voice.play_sleepy()
        self.say("像水一样融化趴下来陪你啦~ ♥", 2400)

    def open_daily_fortune(self) -> None:
        today = today_key()
        fortune = get_daily_fortune(today)
        if self.config.last_fortune_date != today:
            self.config.last_fortune_date = today
            self._add_affection(2)
        if not self.is_perched:
            self.fsm.set_state(PetState.HAPPY, duration_ms=2600)
        self._spawn_hearts(4)
        self.voice.play_trill()
        self.say(f"今日签：{fortune.rank}", 2600)

        if self._fortune_dialog is not None:
            self._fortune_dialog.close()
        if self._evolution_dialog is not None:
            self._evolution_dialog.close()
        self._fortune_dialog = FortuneCardDialog(fortune, ribbon_theme=self.config.show_ribbon)
        area = self._current_work_area()
        self._fortune_dialog.adjustSize()
        dw, dh = self._fortune_dialog.width(), self._fortune_dialog.height()
        fx = max(area.left() + 12, min(self.x() + (self.width() - dw) // 2, area.right() - dw - 12))
        fy = self.y() - dh - 10
        if fy < area.top() + 12:
            fy = area.center().y() - dh // 2
        self._fortune_dialog.move(fx, fy)
        self._fortune_dialog.show()
        self._fortune_dialog.raise_()

    def toggle_sleep(self) -> None:
        if self.fsm.state == PetState.SLEEP:
            self.fsm.set_state(PetState.STRETCH, duration_ms=1720)
            self.voice.play_sleepy()
            self.say("唔喵…伸个大懒腰~♪", 2200)
        else:
            self._perched_hwnd = None
            self._free_perch = False
            self.fsm.set_state(PetState.SLEEP, duration_ms=15000)
            self.voice.play_sleepy()
            self.say("晚安喵… Zzz", 2000)

    def toggle_chase_cursor(self, enabled: bool) -> None:
        self.config.chase_cursor = enabled
        self.config.save()
        if enabled:
            self.voice.play_playful()
            self.say("逗猫模式启动！晃晃鼠标来抓我吧喵♪", 2500)
        else:
            if self.fsm.state == PetState.CHASE:
                self.fsm.set_state(PetState.IDLE)
            self.voice.play_pet()
            self.say("呼…歇一会儿喵~", 1800)

    def toggle_ribbon(self, enabled: bool) -> None:
        self.config.show_ribbon = enabled
        self.config.save()
        self.animator.set_ribbon(enabled)
        self._spawn_hearts(3)
        self.voice.play_trill()
        self.say("戴上小圆同款粉色蝴蝶结啦♪" if enabled else "变回纯黑小猫啦~", 2200)
        self.update()

    def toggle_bubbles(self, enabled: bool) -> None:
        self.config.show_bubbles = enabled
        self.config.save()
        if not enabled:
            self._bubble_text = ""
            self._bubble_ms = 0
        self.update()

    def toggle_sound(self, enabled: bool) -> None:
        self.config.sound_enabled = enabled
        self.config.save()
        self.voice.enabled = enabled
        if enabled:
            self.voice.play_pet()

    def set_scale(self, scale: float) -> None:
        self.config.scale = scale
        self.config.save()
        self.animator.set_scale(scale)
        self._update_geometry_for_scale()
        area = self._current_work_area()
        if not self.is_perched:
            self.move(max(area.left(), min(self.x(), area.right() - self.width() + 1)), self._ground_y(area))
        self.update()

    def _save_position(self) -> None:
        self.config.last_x = self.x()
        self.config.save()

    def _setup_tray(self) -> None:
        icon_path = resource_path("assets", "icon.png")
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("小圆风赛璐璐小黑猫")

        menu = QMenu()
        menu.addAction("召回小黑猫", self.summon_to_center)
        menu.addAction("打开设置气泡", lambda: self.open_bubble_menu(True))
        menu.addSeparator()
        menu.addAction("退出", self.quit_app)
        self._tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.show()

    def quit_app(self) -> None:
        self._save_position()
        if self._bubble_menu is not None:
            self._bubble_menu.close()
        if self._fortune_dialog is not None:
            self._fortune_dialog.close()
        if self._evolution_dialog is not None:
            self._evolution_dialog.close()
        self.tray.hide()
        QApplication.quit()
