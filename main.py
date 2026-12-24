"""Entry point for the Madoka-inspired pixel-art black cat desktop pet."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.pet_window import BlackCatPetWindow


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("MadokaBlackCat")

    pet = BlackCatPetWindow()
    pet.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
