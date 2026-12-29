"""Thomas-Pigeon inspired radial floating bubble menu + sleek secondary settings card (PySide6 / macOS)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class _MoreCard(QFrame):
    """Dark rounded secondary settings card for low-frequency options."""

    def __init__(self, pet, menu_win, accent: str) -> None:
        super().__init__(menu_win)
        self._pet = pet
        self._menu = menu_win
        self._accent = accent
        self.setFixedWidth(248)
        self.setStyleSheet(
            f"QFrame {{ background-color: rgba(26, 24, 42, 245); "
            f"border: 1.6px solid {accent}; border-radius: 16px; }}"
        )

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(7)

        hdr = QHBoxLayout()
        t = QLabel("⚙️ 其余设置")
        t.setStyleSheet("color: #F5F2FC; font-size: 12px; font-weight: 600; border: none; background: transparent;")
        aff = QLabel(f"♥ 好感度 {pet.config.affection}")
        aff.setStyleSheet(f"color: {accent}; font-size: 11px; border: none; background: transparent;")
        hdr.addWidget(t)
        hdr.addStretch(1)
        hdr.addWidget(aff)
        lay.addLayout(hdr)

        lay.addWidget(self._divider())

        # Mystery growth progress + unlocked stage switcher ("防止怀念小时候")
        max_stage = pet.config.max_unlocked_stage
        cur_stage = pet.config.selected_stage
        cur_aff = pet.config.affection

        prog_hdr = QHBoxLayout()
        if max_stage < 3:
            target = pet.config.next_threshold_for(max_stage)
            pl = QLabel("🌱 下一阶段形态：???")
            pl.setStyleSheet("color: #ECE8F8; font-size: 11.5px; font-weight: 600; border: none; background: transparent;")
            pn = QLabel(f"{min(cur_aff, target)} / {target}")
            pn.setStyleSheet(f"color: {accent}; font-size: 11px; border: none; background: transparent;")
            prog_hdr.addWidget(pl)
            prog_hdr.addStretch(1)
            prog_hdr.addWidget(pn)
            lay.addLayout(prog_hdr)

            track = QFrame()
            track.setFixedHeight(6)
            track.setStyleSheet("background: rgba(255,255,255,30); border: none; border-radius: 3px;")
            fill = QFrame(track)
            pct = max(0.0, min(1.0, cur_aff / float(target)))
            fill.setFixedHeight(6)
            fill.setFixedWidth(max(6 if pct > 0 else 0, int(round(216 * pct))))
            fill.setStyleSheet(f"background: {accent}; border: none; border-radius: 3px;")
            lay.addWidget(track)
        else:
            pl = QLabel("👑 全部成长形态已解锁")
            pl.setStyleSheet(f"color: {accent}; font-size: 11.5px; font-weight: 600; border: none; background: transparent;")
            pn = QLabel("MAX")
            pn.setStyleSheet("color: #FFE49E; font-size: 11px; font-weight: 700; border: none; background: transparent;")
            prog_hdr.addWidget(pl)
            prog_hdr.addStretch(1)
            prog_hdr.addWidget(pn)
            lay.addLayout(prog_hdr)

        stage_defs = [(0, "🐱 小黑猫", 0), (1, "🐈 大黑猫", 100), (2, "🐯 黑老虎", 200), (3, "🐃 黑水牛", 300)]
        for row_items in (stage_defs[:2], stage_defs[2:]):
            st_row = QHBoxLayout()
            st_row.setSpacing(4)
            for idx, label, req in row_items:
                unlocked = idx <= max_stage
                selected = unlocked and (cur_stage == idx)
                sb = QPushButton(label if unlocked else "🔒 ???")
                sb.setEnabled(unlocked)
                sb.setToolTip("点击切换形态" if unlocked else f"好感度达到 {req} 自动解锁")
                sb.setCursor(Qt.CursorShape.PointingHandCursor if unlocked else Qt.CursorShape.ArrowCursor)
                bg = accent if selected else ("rgba(255,255,255,28)" if unlocked else "rgba(255,255,255,14)")
                fg = "#161222" if selected else ("#ECE8F8" if unlocked else "#807C94")
                sb.setStyleSheet(
                    f"QPushButton {{ background: {bg}; color: {fg}; border: none; border-radius: 8px; "
                    f"padding: 4px 0px; font-size: 11px; font-weight: {'700' if selected else '400'}; }}"
                )
                if unlocked:
                    sb.clicked.connect(lambda _=False, s=idx: (menu_win.close(), pet.set_stage(s)))
                st_row.addWidget(sb)
            lay.addLayout(st_row)

        lay.addWidget(self._divider())
        lay.addLayout(self._toggle_row("💬 显示气泡台词", pet.config.show_bubbles, pet.toggle_bubbles))
        lay.addLayout(self._toggle_row("🔊 猫猫语音", pet.config.sound_enabled, pet.toggle_sound))

        sz_lbl = QLabel("🔍 小猫大小")
        sz_lbl.setStyleSheet("color: #E2DEF0; font-size: 12px; border: none; background: transparent; margin-top: 2px;")
        lay.addWidget(sz_lbl)

        sz_row = QHBoxLayout()
        sz_row.setSpacing(4)
        for label, val in [("小", 0.75), ("标准", 1.0), ("大", 1.5), ("超大", 2.0)]:
            cur = abs(pet.config.scale - val) < 0.01
            b = QPushButton(label)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ background: {accent if cur else 'rgba(255,255,255,26)'}; "
                f"color: {'#161222' if cur else '#ECE8F8'}; border: none; border-radius: 8px; "
                f"padding: 4px 0px; font-size: 11px; font-weight: {'700' if cur else '400'}; }}"
            )
            b.clicked.connect(lambda _=False, v=val: (menu_win.close(), pet.set_scale(v)))
            sz_row.addWidget(b)
        lay.addLayout(sz_row)

        lay.addWidget(self._divider())

        summon_btn = QPushButton("📍 召回屏幕中央")
        summon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        summon_btn.setStyleSheet(
            "QPushButton { text-align: left; background: rgba(255,255,255,24); color: #F2EEFC; "
            "border: none; border-radius: 9px; padding: 6px 10px; font-size: 12px; }"
            "QPushButton:hover { background: rgba(255,255,255,40); }"
        )
        summon_btn.clicked.connect(lambda: (menu_win.close(), pet.summon_to_center()))
        lay.addWidget(summon_btn)

        quit_btn = QPushButton("⏻ 退出小黑猫")
        quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quit_btn.setStyleSheet(
            "QPushButton { text-align: left; background: rgba(244,63,94,48); color: #FFC6D0; "
            "border: none; border-radius: 9px; padding: 6px 10px; font-size: 12px; }"
            "QPushButton:hover { background: rgba(244,63,94,76); }"
        )
        quit_btn.clicked.connect(lambda: (menu_win.close(), pet.quit_app()))
        lay.addWidget(quit_btn)

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(255,255,255,28); border: none;")
        return line

    def _toggle_row(self, text: str, initial: bool, cb) -> QHBoxLayout:
        row = QHBoxLayout()
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #ECE8F8; font-size: 12px; border: none; background: transparent;")
        state = [initial]
        btn = QPushButton()
        btn.setCursor(Qt.CursorShape.PointingHandCursor)

        def refresh() -> None:
            on = state[0]
            btn.setText("已开启" if on else "已关闭")
            btn.setStyleSheet(
                f"QPushButton {{ background: {self._accent if on else 'rgba(255,255,255,30)'}; "
                f"color: {'#161222' if on else '#C6C2D6'}; border: none; border-radius: 10px; "
                f"padding: 3px 10px; font-size: 11px; font-weight: 600; }}"
            )

        refresh()

        def clicked() -> None:
            state[0] = not state[0]
            refresh()
            cb(state[0])

        btn.clicked.connect(clicked)
        row.addWidget(lbl)
        row.addStretch(1)
        row.addWidget(btn)
        return row


class BubbleMenuWindow(QWidget):
    """Frameless transparent radial floating bubble menu around the cat."""

    RING_W = 380
    RING_H = 390
    MORE_W = 252

    def __init__(self, pet, open_more: bool = False) -> None:
        super().__init__(None)
        self._pet = pet
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Popup
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(self.RING_W + self.MORE_W + 16, self.RING_H + 30)

        accent = "#FF86B8" if pet.config.show_ribbon else "#FFD648"
        cx, cy = self.RING_W // 2, 190

        is_sleeping = pet.is_sleeping
        is_perched = pet.is_perched
        is_chasing = pet.config.chase_cursor
        has_ribbon = pet.config.show_ribbon

        self._add_bubble("✨ 今日运势签", cx - 154, cy - 122, accent, False, lambda: (self.close(), pet.open_daily_fortune()))
        self._add_bubble("🐟 喂小鱼·摸摸头", cx + 22, cy - 122, accent, False, lambda: (self.close(), pet.feed_and_pet_combo()))
        self._add_bubble("☀️ 叫醒小猫" if is_sleeping else "💤 哄它睡觉", cx - 182, cy - 58, accent, is_sleeping, lambda: (self.close(), pet.toggle_sleep()))
        self._add_bubble("🎯 逗猫追鼠标", cx + 66, cy - 58, accent, is_chasing, lambda: (self.close(), pet.toggle_chase_cursor(not pet.config.chase_cursor)))
        self._add_bubble("🪟 跳回底部" if is_perched else "🪟 趴下来休息", cx - 172, cy + 8, accent, is_perched, lambda: (self.close(), pet.toggle_perch_pose()))
        self._add_bubble("🎀 粉色蝴蝶结", cx + 56, cy + 8, accent, has_ribbon, lambda: (self.close(), pet.toggle_ribbon(not pet.config.show_ribbon)))

        more_btn = self._add_bubble("⚙️ 更多设置", cx - 48, cy + 72, accent, open_more, None)

        self._more_card = _MoreCard(pet, self, accent)
        self._more_card.move(self.RING_W + 4, 14)
        self._more_card.adjustSize()
        self._more_card.setVisible(open_more)

        def toggle_more() -> None:
            show = not self._more_card.isVisible()
            self._more_card.setVisible(show)
            if show:
                area = QGuiApplication.primaryScreen().availableGeometry()
                if self.x() + self.width() > area.right() - 4:
                    self.move(max(area.left() + 4, area.right() - self.width() - 4), self.y())

        more_btn.clicked.connect(toggle_more)
        self._position_around_pet(cx, cy, open_more)

    def _add_bubble(self, text: str, x: int, y: int, accent: str, active: bool, cb) -> QPushButton:
        btn = QPushButton(text, self)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bg = accent if active else "rgba(26, 24, 42, 242)"
        fg = "#161222" if active else "#FFF9F2"
        btn.setStyleSheet(
            f"QPushButton {{ background: {bg}; color: {fg}; border: 1.6px solid {accent}; "
            f"border-radius: 16px; padding: 6px 12px; font-size: 12px; font-weight: {'700' if active else '600'}; }}"
            f"QPushButton:hover {{ background: {accent}; color: #161222; }}"
        )
        btn.adjustSize()
        btn.move(max(4, x), max(4, y))
        if cb is not None:
            btn.clicked.connect(cb)
        return btn

    def _position_around_pet(self, cx: int, cy: int, more_open: bool) -> None:
        screen = QGuiApplication.screenAt(self._pet.frameGeometry().center()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        pet_cx = self._pet.x() + self._pet.width() // 2
        pet_cy = self._pet.y() + self._pet.height() - int(self._pet.animator.sprite_height * 0.52)

        nx = pet_cx - cx
        ny = pet_cy - cy
        active_w = self.width() if more_open else self.RING_W
        nx = max(area.left() + 4, min(nx, area.right() - active_w - 4))
        ny = max(area.top() + 4, min(ny, area.bottom() - self.height() - 4))
        self.move(nx, ny)
