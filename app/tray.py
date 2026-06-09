"""
tray.py — System tray icon and right-click context menu.
"""
from __future__ import annotations

import os

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon, QApplication
from app.config import get_base_path

ASSETS = os.path.join(get_base_path(), "assets")


class TrayIcon(QSystemTrayIcon):
    """
    System tray icon for Volume Control.
    - Left-click: show/hide main window
    - Right-click: context menu (Open, Mute All, Settings, Exit)
    """

    def __init__(self, main_window, config, parent=None):
        icon_path = os.path.join(ASSETS, "icon.png")
        icon = QIcon(icon_path) if os.path.isfile(icon_path) else QIcon()
        super().__init__(icon, parent)

        self._win = main_window
        self._cfg = config
        self._all_muted = False

        self.setToolTip("Volume Control")
        self._build_menu()
        self.activated.connect(self._on_activated)

        # Store tray reference in the window so closeEvent can find it
        self._win.setProperty("tray_icon", self)

    # ── Menu ───────────────────────────────────────────────────────────────

    def _build_menu(self):
        menu = QMenu()

        act_open = menu.addAction("🔊  Open Volume Control")
        act_open.triggered.connect(self._win.show_window)

        menu.addSeparator()

        self._act_mute = menu.addAction("🔇  Mute All")
        self._act_mute.triggered.connect(self._toggle_mute_all)

        menu.addSeparator()

        act_settings = menu.addAction("⚙  Settings")
        act_settings.triggered.connect(self._open_settings)

        menu.addSeparator()

        act_exit = menu.addAction("✖  Exit")
        act_exit.triggered.connect(self._quit)

        self.setContextMenu(menu)

    # ── Slots ──────────────────────────────────────────────────────────────

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self._win.isVisible():
                self._win.hide()
            else:
                self._win.show_window()

    def _toggle_mute_all(self):
        from app.audio.session_manager import mute_all_sessions, get_master_mute
        self._all_muted = not self._all_muted
        mute_all_sessions(self._all_muted)
        self._act_mute.setText(
            "🔊  Unmute All" if self._all_muted else "🔇  Mute All"
        )

    def _open_settings(self):
        self._win.show_window()
        self._win._open_settings()

    def _quit(self):
        app = QApplication.instance()
        self._win._shutdown()
        self.hide()
        if app:
            app.quit()
