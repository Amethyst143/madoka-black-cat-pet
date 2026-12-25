"""Cross-platform resource and user-data path resolution (Windows & macOS PyInstaller)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "MadokaBlackCat"


def resource_path(*parts: str) -> Path:
    """Resolve bundled asset paths in both source and frozen (.exe/.app) modes."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(getattr(sys, "_MEIPASS"))
    else:
        base = Path(__file__).resolve().parent.parent
    return base.joinpath(*parts)


def user_data_dir() -> Path:
    """Store user config in the OS-standard per-user AppData / Application Support directory."""
    if sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        appdata = os.environ.get("APPDATA")
        path = (Path(appdata) / APP_NAME) if appdata else (Path.home() / f".{APP_NAME.lower()}")
    path.mkdir(parents=True, exist_ok=True)
    return path
