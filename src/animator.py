"""Sprite sheet slicing, crisp high-quality scaling, and horizontal flip caching."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTransform

from src.resources import resource_path

ANIMATIONS = ("idle", "walk", "sleep", "drag", "happy", "eat", "groom", "chase")

# Milliseconds per frame for each animation
FRAME_DURATIONS_MS: dict[str, int] = {
    "idle": 340,
    "walk": 165,
    "sleep": 560,
    "drag": 150,
    "happy": 210,
    "eat": 240,
    "groom": 280,
    "chase": 115,
}


class CatAnimator:
    """Loads square-frame cel-shaded sprite sheets and serves smooth scaled QPixmap frames."""

    def __init__(self, scale: float = 1.0, show_ribbon: bool = False) -> None:
        self._raw_frames: dict[str, dict[str, list[QPixmap]]] = {}
        self._scaled_cache: dict[tuple[str, str, int, int], list[QPixmap]] = {}
        self.scale = scale
        self.show_ribbon = show_ribbon

        self._current_anim = "idle"
        self._frame_index = 0
        self._elapsed_ms = 0

        self._load_all_sheets()

    def _load_all_sheets(self) -> None:
        for variant in ("cat", "cat_ribbon"):
            self._raw_frames[variant] = {}
            for anim in ANIMATIONS:
                sheet_path = resource_path("assets", variant, f"{anim}.png")
                sheet = QPixmap(str(sheet_path))
                if sheet.isNull():
                    raise FileNotFoundError(f"Missing sprite sheet: {sheet_path}")
                # Horizontal strip of square frames (frame_size == sheet.height())
                frame_size = sheet.height()
                count = max(1, sheet.width() // frame_size)
                frames = [
                    sheet.copy(i * frame_size, 0, frame_size, frame_size)
                    for i in range(count)
                ]
                self._raw_frames[variant][anim] = frames

    @property
    def sprite_px(self) -> int:
        return int(round(140 * self.scale))

    def set_scale(self, scale: float) -> None:
        if scale != self.scale:
            self.scale = scale

    def set_ribbon(self, enabled: bool) -> None:
        self.show_ribbon = enabled

    def set_animation(self, anim: str) -> None:
        if anim not in ANIMATIONS:
            anim = "idle"
        if anim != self._current_anim:
            self._current_anim = anim
            self._frame_index = 0
            self._elapsed_ms = 0

    def advance(self, dt_ms: int) -> None:
        duration = FRAME_DURATIONS_MS.get(self._current_anim, 200)
        self._elapsed_ms += dt_ms
        if self._elapsed_ms >= duration:
            steps = self._elapsed_ms // duration
            self._elapsed_ms %= duration
            frames = self._raw_frames[self._variant()][self._current_anim]
            self._frame_index = (self._frame_index + steps) % len(frames)

    def current_pixmap(self, direction: int = 1) -> QPixmap:
        variant = self._variant()
        size = self.sprite_px
        facing = 1 if direction >= 0 else -1
        key = (variant, self._current_anim, size, facing)
        cached = self._scaled_cache.get(key)
        if cached is None:
            raw_list = self._raw_frames[variant][self._current_anim]
            scaled_list: list[QPixmap] = []
            flip = QTransform().scale(-1, 1)
            for pm in raw_list:
                base = pm if facing == 1 else pm.transformed(flip)
                scaled = base.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                scaled_list.append(scaled)
            self._scaled_cache[key] = scaled_list
            cached = scaled_list
        return cached[self._frame_index % len(cached)]

    def _variant(self) -> str:
        return "cat_ribbon" if self.show_ribbon else "cat"
