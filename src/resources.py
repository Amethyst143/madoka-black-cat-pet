"""Resource and user-data path resolution compatible with PyInstaller --onefile."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "MadokaBlackCat"


def resource_path(*parts: str) -> Path:
    """Resolve bundled asset paths in both source and frozen (.exe) modes."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(getattr(sys, "_MEIPASS"))
    else:
        base = Path(__file__).resolve().parent.parent
    return base.joinpath(*parts)


def user_data_dir() -> Path:
    """Store user config under %APPDATA% so the standalone .exe works from any folder."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        path = Path(appdata) / APP_NAME
    else:
        path = Path.home() / f".{APP_NAME.lower()}"
    path.mkdir(parents=True, exist_ok=True)
    return path
