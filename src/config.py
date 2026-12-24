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
    click_through: bool = False
    show_ribbon: bool = False
    show_bubbles: bool = True
    chase_cursor: bool = False
    perch_windows: bool = True
    affection: int = 0
    last_x: int | None = None
    last_fortune_date: str = ""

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
        # Always start interactive on launch so users are never stuck in click-through mode
        cfg.click_through = False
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
