"""
main.py — Entry point for Volume Control.

Run with:
    python main.py

Requires Python 3.12 and the packages in requirements.txt.
Note: Global hotkeys require the script to run with standard user permissions
(the `keyboard` library works best without UAC elevation on Windows 10/11).
"""
from __future__ import annotations

import os
import sys

# ── High-DPI support (must be set before creating QApplication) ────────────
os.environ.setdefault("QT_FONT_DPI", "96")
os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.config import Config
from app.hotkeys import HotkeyManager
from app.ui.main_window import MainWindow
from app.ui.styles import get_style
from app.tray import TrayIcon


def main() -> int:
    # ── Create QApplication ─────────────────────────────────────────────────
    app = QApplication(sys.argv)
    app.setApplicationName("Volume Control")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("VolumeControl")

    # Prevent the app from quitting when the last window is hidden (tray mode)
    app.setQuitOnLastWindowClosed(False)

    # ── Load config ─────────────────────────────────────────────────────────
    cfg = Config.load()

    # ── Apply dark stylesheet ───────────────────────────────────────────────
    app.setStyleSheet(get_style(cfg.ui_scale))

    # ── Check system tray availability ──────────────────────────────────────
    if not QSystemTrayIconAvailable():
        QMessageBox.warning(
            None,
            "System Tray Unavailable",
            "Your system does not support the system tray.\n"
            "The application will run in normal window mode.",
        )
        cfg.start_minimized = False

    # ── Hotkeys ─────────────────────────────────────────────────────────────
    hk = HotkeyManager()
    try:
        hk.register(cfg.hotkeys)
    except Exception as e:
        print(f"[main] Could not register hotkeys: {e}")

    # ── Main window ─────────────────────────────────────────────────────────
    win = MainWindow(config=cfg, hotkey_manager=hk)

    # ── System tray ─────────────────────────────────────────────────────────
    tray = TrayIcon(main_window=win, config=cfg)
    tray.show()

    # ── Show or start minimized ─────────────────────────────────────────────
    if cfg.start_minimized:
        # Show a balloon notification so the user knows where the app went
        from PyQt6.QtGui import QIcon as _QIcon
        from app.config import get_base_path
        icon_path = os.path.join(get_base_path(), "assets", "icon.png")
        tray.showMessage(
            "Volume Control",
            "Volume Control is running in the system tray.\n"
            "Click the icon to open it.",
            _QIcon(icon_path) if os.path.isfile(icon_path) else _QIcon(),
            3000,
        )
    else:
        win.show()

    return app.exec()


def QSystemTrayIconAvailable() -> bool:
    from PyQt6.QtWidgets import QSystemTrayIcon
    return QSystemTrayIcon.isSystemTrayAvailable()


if __name__ == "__main__":
    sys.exit(main())
