"""Persistent configuration for the Madoka-inspired black cat desktop pet."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from src.resources import user_data_dir

CONFIG_FILE = "config.json"


@dataclass
class PetConfig:
    scale: float = 1.0
    always_on_top: bool = True
    show_ribbon: bool = False
    show_bubbles: bool = True
    sound_enabled: bool = True
    chase_cursor: bool = False
    perch_windows: bool = True
    affection: int = 0
    selected_stage: int = 0
    max_unlocked_stage: int = 0
    last_x: int | None = None
    last_fortune_date: str = ""

    @staticmethod
    def stage_for_affection(affection: int) -> int:
        if affection >= 300:
            return 3
        if affection >= 200:
            return 2
        if affection >= 100:
            return 1
        return 0

    @staticmethod
    def next_threshold_for(max_stage: int) -> int:
        if max_stage <= 0:
            return 100
        if max_stage == 1:
            return 200
        return 300

    @classmethod
    def load(cls) -> "PetConfig":
        path = user_data_dir() / CONFIG_FILE
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()

        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        cfg = cls(**filtered)
        if cfg.scale not in (0.75, 1.0, 1.5, 2.0):
            cfg.scale = 1.0
        by_aff = cls.stage_for_affection(cfg.affection)
        cfg.max_unlocked_stage = max(by_aff, max(0, min(3, int(cfg.max_unlocked_stage))))
        cfg.selected_stage = max(0, min(cfg.max_unlocked_stage, int(cfg.selected_stage)))
        return cfg

    def save(self) -> None:
        path = user_data_dir() / CONFIG_FILE
        try:
            path.write_text(
                json.dumps(asdict(self), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass
