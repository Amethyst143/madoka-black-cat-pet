"""Sprite sheet slicing, high-quality scaling, and horizontal flip caching (supports 10 animations incl. perch & stretch)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTransform

from src.resources import resource_path

ANIMATIONS = ("idle", "walk", "chase", "sleep", "drag", "happy", "eat", "groom", "perch", "stretch")

FRAME_DURATIONS_MS: dict[str, int] = {
    "idle": 320,
    "walk": 165,
    "chase": 135,
    "sleep": 520,
    "drag": 140,
    "happy": 190,
    "eat": 210,
    "groom": 250,
    "perch": 320,
    "stretch": 215,
}


class CatAnimator:
    """Loads cel-shaded sprite sheets (160x160 square + 184x128 wide liquid-perch) and serves smooth frames."""

    def __init__(self, scale: float = 1.0, show_ribbon: bool = False, stage: int = 0) -> None:
        self._raw_frames: dict[str, dict[str, list[QPixmap]]] = {}
        self._scaled_cache: dict[tuple[str, str, int, int, int], list[QPixmap]] = {}
        self.scale = scale
        self.show_ribbon = show_ribbon
        self.stage = max(0, min(3, stage))

        self._current_anim = "idle"
        self._frame_index = 0
        self._elapsed_ms = 0

        self._load_all_sheets()

    def _load_all_sheets(self) -> None:
        for variant in ("cat", "cat_ribbon", "bigcat", "bigcat_ribbon", "tiger", "tiger_ribbon", "buffalo", "buffalo_ribbon"):
            self._raw_frames[variant] = {}
            for anim in ANIMATIONS:
                sheet_path = resource_path("assets", variant, f"{anim}.png")
                sheet = QPixmap(str(sheet_path))
                if sheet.isNull():
                    raise FileNotFoundError(f"Missing sprite sheet: {sheet_path}")
                frame_w = 184 if anim == "perch" else sheet.height()
                frame_h = sheet.height()
                count = max(1, sheet.width() // frame_w)
                frames = [sheet.copy(i * frame_w, 0, frame_w, frame_h) for i in range(count)]
                self._raw_frames[variant][anim] = frames

    @staticmethod
    def _variant_for(stage: int, ribbon: bool) -> str:
        base = "buffalo" if stage == 3 else ("tiger" if stage == 2 else ("bigcat" if stage == 1 else "cat"))
        return f"{base}_ribbon" if ribbon else base

    def get_idle_preview(self, stage: int, ribbon: bool) -> QPixmap:
        return self._raw_frames[self._variant_for(stage, ribbon)]["idle"][0]

    @property
    def stage_scale_factor(self) -> float:
        if self.stage == 3:
            return 1.30
        if self.stage == 2:
            return 1.22
        if self.stage == 1:
            return 1.14
        return 1.0

    @property
    def sprite_width(self) -> int:
        base_w = 172 if self._current_anim == "perch" else 140
        return int(round(base_w * self.scale * self.stage_scale_factor))

    @property
    def sprite_height(self) -> int:
        base_h = 120 if self._current_anim == "perch" else 140
        return int(round(base_h * self.scale * self.stage_scale_factor))

    @property
    def sprite_px(self) -> int:
        return int(round(140 * self.scale * self.stage_scale_factor))

    def set_scale(self, scale: float) -> None:
        self.scale = scale

    def set_ribbon(self, enabled: bool) -> None:
        self.show_ribbon = enabled

    def set_stage(self, stage: int) -> None:
        self.stage = max(0, min(3, stage))

    def set_animation(self, anim: str) -> None:
        if anim not in ANIMATIONS:
            anim = "idle"
        if anim != self._current_anim:
            self._current_anim = anim
            self._frame_index = 0
            self._elapsed_ms = 0

    def advance(self, dt_ms: int) -> None:
        duration = FRAME_DURATIONS_MS.get(self._current_anim, 200)
        if self.stage == 3:
            duration = int(duration * 1.75)
        self._elapsed_ms += dt_ms
        if self._elapsed_ms >= duration:
            steps = self._elapsed_ms // duration
            self._elapsed_ms %= duration
            frames = self._raw_frames[self._variant()][self._current_anim]
            self._frame_index = (self._frame_index + steps) % len(frames)

    def current_pixmap(self, direction: int = 1) -> QPixmap:
        variant = self._variant()
        w = self.sprite_width
        h = self.sprite_height
        facing = 1 if direction >= 0 else -1
        key = (variant, self._current_anim, w, h, facing)
        cached = self._scaled_cache.get(key)
        if cached is None:
            raw_list = self._raw_frames[variant][self._current_anim]
            scaled_list: list[QPixmap] = []
            flip = QTransform().scale(-1, 1)
            for pm in raw_list:
                base = pm if facing == 1 else pm.transformed(flip)
                scaled = base.scaled(
                    w, h,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                scaled_list.append(scaled)
            self._scaled_cache[key] = scaled_list
            cached = scaled_list
        return cached[self._frame_index % len(cached)]

    def _variant(self) -> str:
        return self._variant_for(self.stage, self.show_ribbon)
