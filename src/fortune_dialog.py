"""Cute cel-styled floating popup card for the daily cat fortune slip."""

from __future__ import annotations

import random

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.fortune import CatFortune, get_daily_fortune, today_key
from src.resources import resource_path


class FortuneCardDialog(QWidget):
    """Frameless rounded floating card showing the black cat's daily fortune."""

    def __init__(self, fortune: CatFortune, ribbon_theme: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._ribbon_theme = ribbon_theme
        self._fortune = fortune

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(308)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        # Header row with icon + title
        header = QHBoxLayout()
        header.setSpacing(10)

        icon_lbl = QLabel()
        icon_path = resource_path("assets", "icon.png")
        if icon_path.exists():
            pm = QPixmap(str(icon_path)).scaled(
                42,
                42,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            icon_lbl.setPixmap(pm)
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        sub_lbl = QLabel(f"小黑猫每日运势签 · {today_key()}")
        sub_lbl.setStyleSheet("color: #B8B2CC; font-size: 11px;")
        self._rank_lbl = QLabel()
        self._rank_lbl.setStyleSheet(
            f"color: {'#FF9AC5' if ribbon_theme else '#FFD95A'}; "
            "font-size: 18px; font-weight: 700;"
        )
        title_col.addWidget(sub_lbl)
        title_col.addWidget(self._rank_lbl)
        header.addLayout(title_col, 1)
        layout.addLayout(header)

        self._title_lbl = QLabel()
        self._title_lbl.setStyleSheet("color: #FFF8F0; font-size: 14px; font-weight: 600;")
        layout.addWidget(self._title_lbl)

        self._msg_lbl = QLabel()
        self._msg_lbl.setWordWrap(True)
        self._msg_lbl.setStyleSheet("color: #E6E2F2; font-size: 13px; line-height: 1.5;")
        layout.addWidget(self._msg_lbl)

        self._lucky_lbl = QLabel()
        self._lucky_lbl.setStyleSheet(
            "background-color: rgba(255, 255, 255, 18); "
            "color: #FFE49E; border-radius: 8px; padding: 6px 10px; font-size: 12px;"
        )
        layout.addWidget(self._lucky_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        accent = "#FF7EB6" if ribbon_theme else "#F5BE3B"
        accent_hover = "#FF99C6" if ribbon_theme else "#FFD261"

        reroll_btn = QPushButton("再抽趣味签")
        reroll_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reroll_btn.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,22); color: #E8E4F5; "
            "border: 1px solid rgba(255,255,255,40); border-radius: 8px; padding: 6px 12px; font-size: 12px; }"
            "QPushButton:hover { background: rgba(255,255,255,38); }"
        )
        reroll_btn.clicked.connect(self._draw_bonus)

        ok_btn = QPushButton("收下好运 ♥")
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #1A1626; font-weight: 700; "
            "border: none; border-radius: 8px; padding: 6px 16px; font-size: 12px; }}"
            f"QPushButton:hover {{ background: {accent_hover}; }}"
        )
        ok_btn.clicked.connect(self.close)

        btn_row.addWidget(reroll_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        self.setFont(QFont("Microsoft YaHei UI", 9))
        self._apply_fortune(fortune)

    def _apply_fortune(self, fortune: CatFortune) -> None:
        self._fortune = fortune
        self._rank_lbl.setText(fortune.rank)
        self._title_lbl.setText(f"「{fortune.title}」")
        self._msg_lbl.setText(fortune.message)
        self._lucky_lbl.setText(f"🐾 {fortune.lucky_item}")
        self.adjustSize()

    def _draw_bonus(self) -> None:
        bonus = get_daily_fortune(salt=str(random.randint(1, 999999)))
        self._apply_fortune(bonus)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(2, 2, -2, -2)
        painter.setBrush(QColor(26, 24, 38, 246))
        border_color = QColor(255, 134, 184, 235) if self._ribbon_theme else QColor(255, 214, 72, 235)
        painter.setPen(QPen(border_color, 2.0))
        painter.drawRoundedRect(rect, 16, 16)
