"""Celebration popup card when the black cat evolves to Stage 2 (Big Cat) or Stage 3 (Black Tiger)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget


class EvolutionCardDialog(QWidget):
    """Dark rounded celebration popup matching the FortuneCardDialog style."""

    def __init__(self, new_stage: int, preview_pixmap: QPixmap, ribbon_theme: bool = False) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(330)

        accent = "#FF86B8" if ribbon_theme else "#FFD648"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame {{ background-color: rgba(26, 24, 42, 248); "
            f"border: 2px solid {accent}; border-radius: 18px; }}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        badge = QLabel(
            "🐃 隐藏终极形态解锁！" if new_stage == 3 else ("👑 终极形态进化解锁！" if new_stage == 2 else "✨ 成长形态进化解锁！")
        )
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"color: {accent}; background: rgba(255,255,255,20); border: 1px solid {accent}; "
            "border-radius: 11px; padding: 3px 12px; font-size: 12px; font-weight: 700;"
        )
        lay.addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)

        avatar = QLabel()
        avatar.setFixedSize(108, 108)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet("background: rgba(255,255,255,22); border: none; border-radius: 54px;")
        if not preview_pixmap.isNull():
            avatar.setPixmap(
                preview_pixmap.scaled(
                    94, 94,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        lay.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignCenter)

        title = QLabel(
            "进化成了「憨憨黑水牛」！！"
            if new_stage == 3
            else ("进化成了「奶凶黑色大老虎」！" if new_stage == 2 else "小黑猫长成「优雅大黑猫」啦！")
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color: #FFF8F0; font-size: 15px; font-weight: 700; border: none; background: transparent;")
        lay.addWidget(title)

        desc_text = (
            "好感度突破 300！连大老虎都佛系进化成了一头慢悠悠的黑水牛——它反应总是慢半拍，平时最爱在桌面上慢慢吃青草，还会发出低沉温柔的「哞~~~」 ♥"
            if new_stage == 3
            else (
                "好感度突破 200！额头长出了淡淡的「王」字虎纹，连叫声都变成了奶凶的「嗷呜~」，但依然最喜欢蹭你手心 ♥"
                if new_stage == 2
                else "好感度突破 100！在你的陪伴下，小黑猫长高了，尾巴变得毛茸茸，叫声也更温柔啦♪"
            )
        )
        desc = QLabel(desc_text)
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet("color: #E6E2F2; font-size: 12.5px; border: none; background: transparent;")
        lay.addWidget(desc)

        tip = QLabel("💡 随时可以右键 → ⚙️ 更多设置 自由切换已解锁形态，想念小时候随时变回去哦~")
        tip.setWordWrap(True)
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip.setStyleSheet(
            "color: #FFE49E; background: rgba(255,255,255,22); border: none; "
            "border-radius: 10px; padding: 7px 10px; font-size: 11.5px;"
        )
        lay.addWidget(tip)

        ok_btn = QPushButton(
            "摸摸憨憨黑水牛 ♥" if new_stage == 3 else ("摸摸奶凶大老虎 ♥" if new_stage == 2 else "摸摸优雅大黑猫 ♥")
        )
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: #181424; border: none; border-radius: 12px; "
            "padding: 7px 18px; font-size: 12.5px; font-weight: 700; }}"
        )
        ok_btn.clicked.connect(self.close)
        lay.addWidget(ok_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        outer.addWidget(card)
        self._drag_offset = None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
