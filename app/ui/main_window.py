"""
main_window.py — Main window.

Key changes:
- SessionWatcher (event-based) replaces SessionWorker (1.5s poll)
- Pinned apps shown as PinnedCard when not producing audio
- "＋ Add App" toolbar button opens AddAppDialog
- When a pinned app gains an audio session, its desired volume is auto-applied
"""
from __future__ import annotations

from typing import Dict, List

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QFont, QIcon
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QMainWindow,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from app.audio.session_manager import (
    AudioSession,
    get_all_sessions,
    get_master_volume,
    set_master_volume,
    set_session_volume,
)
from app.audio.session_watcher import SessionWatcher
from app.config import Config, get_base_path
from app.ui.app_card import AppCard, PinnedCard
from app.ui.master_card import MasterCard

import os

ASSETS = os.path.join(get_base_path(), "assets")


class MainWindow(QMainWindow):
    def __init__(self, config: Config, hotkey_manager=None, parent=None):
        super().__init__(parent)
        self._cfg    = config
        self._hk     = hotkey_manager
        self._cards:        Dict[str, AppCard]    = {}   # session_id → AppCard
        self._pinned_cards: Dict[str, PinnedCard] = {}   # process_name → PinnedCard
        self._watcher: SessionWatcher | None = None

        self._build_ui()
        self._start_watcher()
        self._connect_hotkeys()
        self._rebuild_pinned_cards()   # show existing pins immediately

        self.setWindowTitle("Volume Control")
        icon_path = os.path.join(ASSETS, "icon.png")
        if os.path.isfile(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.resize(680, 720)

    # ── Build UI ───────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        self._build_toolbar()

        self._master_card = MasterCard()
        root.addWidget(self._master_card)

        # "PINNED" section label
        self._pin_sec = QLabel("PINNED")
        self._pin_sec.setObjectName("section_label")
        self._pin_sec.setContentsMargins(4, 4, 0, 0)
        self._pin_sec.setVisible(False)
        root.addWidget(self._pin_sec)

        # Scroll area — contains both pinned and active cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._cards_container = QWidget()
        self._cards_layout    = QVBoxLayout(self._cards_container)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(8)

        # Pinned section (at top of list)
        self._pinned_widget = QWidget()
        self._pinned_layout = QVBoxLayout(self._pinned_widget)
        self._pinned_layout.setContentsMargins(0, 0, 0, 0)
        self._pinned_layout.setSpacing(8)
        self._cards_layout.addWidget(self._pinned_widget)

        # Active section label
        self._active_sec = QLabel("ACTIVE AUDIO")
        self._active_sec.setObjectName("section_label")
        self._active_sec.setContentsMargins(4, 4, 0, 0)
        self._cards_layout.addWidget(self._active_sec)

        # Active cards area
        self._active_widget = QWidget()
        self._active_layout = QVBoxLayout(self._active_widget)
        self._active_layout.setContentsMargins(0, 0, 0, 0)
        self._active_layout.setSpacing(8)
        self._active_layout.addStretch()
        self._cards_layout.addWidget(self._active_widget, stretch=1)

        self._empty_lbl = QLabel(
            "🎵  No applications are currently playing audio.\n"
            "Open any app with sound to see it here."
        )
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setObjectName("subtitle_label")
        self._empty_lbl.setFont(QFont("Segoe UI", 11))
        self._empty_lbl.setVisible(False)
        self._active_layout.insertWidget(0, self._empty_lbl)

        scroll.setWidget(self._cards_container)
        root.addWidget(scroll, stretch=1)

        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Initialising…")

    def _build_toolbar(self):
        tb = QToolBar("Main Toolbar")
        tb.setMovable(False)
        tb.setFloatable(False)
        self.addToolBar(tb)

        title_lbl = QLabel("  🔊 Volume Control")
        title_lbl.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title_lbl.setObjectName("app_name_label")
        tb.addWidget(title_lbl)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        tb.addWidget(spacer)

        act_add = QAction("＋  Add App", self)
        act_add.setToolTip("Manually pin an application")
        act_add.triggered.connect(self._open_add_app)
        tb.addAction(act_add)

        act_test = QAction("🎧  Test Audio", self)
        act_test.triggered.connect(self._open_test_dialog)
        tb.addAction(act_test)

        act_refresh = QAction("⟳  Refresh", self)
        act_refresh.setToolTip("Refresh now")
        act_refresh.triggered.connect(self._do_refresh)
        tb.addAction(act_refresh)

        act_settings = QAction("⚙  Settings", self)
        act_settings.triggered.connect(self._open_settings)
        tb.addAction(act_settings)

        act_mute_all = QAction("🔇  Mute All", self)
        act_mute_all.setCheckable(True)
        act_mute_all.triggered.connect(self._on_mute_all_clicked)
        self._act_mute_all = act_mute_all
        tb.addAction(act_mute_all)

    # ── Watcher ────────────────────────────────────────────────────────────

    def _start_watcher(self):
        self._watcher = SessionWatcher(self)
        self._watcher.sessions_changed.connect(self._do_refresh)
        self._watcher.start()

    def _do_refresh(self):
        """Called by watcher on any session event. Runs in main thread."""
        sessions = get_all_sessions()
        self._sync_active_cards(sessions)
        self._sync_pinned_visibility(sessions)
        self._update_status(sessions)

    # ── Active cards ───────────────────────────────────────────────────────

    def _sync_active_cards(self, sessions: List[AudioSession]):
        active_ids = {s.session_id for s in sessions}

        # Remove stale cards
        for sid in list(self._cards):
            if sid not in active_ids:
                card = self._cards.pop(sid)
                self._active_layout.removeWidget(card)
                card.deleteLater()

        # Add / update
        for s in sessions:
            sid = s.session_id
            if sid in self._cards:
                self._cards[sid].update_session(s)
            else:
                # Auto-apply pinned desired volume on first appearance
                if s.name in self._cfg.pinned_apps:
                    desired = self._cfg.pinned_apps[s.name]
                    set_session_volume(sid, desired)

                hk = self._cfg.app_hotkeys.get(s.name, "")
                card = AppCard(s, current_hotkey=hk, parent=self._active_widget)
                card.hotkey_changed.connect(self._on_app_hotkey_changed)
                card.mute_toggled.connect(lambda sid, m: None)
                # Insert before the stretch
                insert_pos = self._active_layout.count() - 1
                self._active_layout.insertWidget(insert_pos, card)
                self._cards[sid] = card

        self._refresh_app_hotkeys()
        has_active = bool(self._cards)
        self._empty_lbl.setVisible(not has_active)
        self._active_sec.setVisible(has_active)

    # ── Pinned cards ───────────────────────────────────────────────────────

    def _rebuild_pinned_cards(self):
        """Create PinnedCard widgets for all pinned apps from config."""
        for proc_name, desired_vol in self._cfg.pinned_apps.items():
            if proc_name not in self._pinned_cards:
                self._add_pinned_card(proc_name, "", desired_vol)

    def _add_pinned_card(self, proc_name: str, exe_path: str, desired_vol: float):
        card = PinnedCard(proc_name, exe_path, desired_vol, self._pinned_widget)
        card.remove_requested.connect(self._on_unpin)
        card.volume_preset_changed.connect(self._on_pinned_vol_changed)
        self._pinned_layout.addWidget(card)
        self._pinned_cards[proc_name] = card
        self._pin_sec.setVisible(True)

    def _sync_pinned_visibility(self, sessions: List[AudioSession]):
        """Hide PinnedCard if the process is now producing audio (show AppCard instead)."""
        active_procs = {s.name for s in sessions}
        for proc_name, pin_card in self._pinned_cards.items():
            pin_card.setVisible(proc_name not in active_procs)
        self._pin_sec.setVisible(
            any(not c.isHidden() for c in self._pinned_cards.values())
        )

    def _on_unpin(self, proc_name: str):
        card = self._pinned_cards.pop(proc_name, None)
        if card:
            self._pinned_layout.removeWidget(card)
            card.deleteLater()
        self._cfg.pinned_apps.pop(proc_name, None)
        self._cfg.save()
        self._pin_sec.setVisible(bool(self._pinned_cards))

    def _on_pinned_vol_changed(self, proc_name: str, vol: float):
        self._cfg.pinned_apps[proc_name] = vol
        self._cfg.save()

    # ── Add App ────────────────────────────────────────────────────────────

    def _open_add_app(self):
        from app.ui.add_app_dialog import AddAppDialog
        already = set(self._cfg.pinned_apps.keys())
        dlg = AddAppDialog(already_pinned=already, parent=self)
        if dlg.exec():
            proc_name, exe_path = dlg.result_process()
            if proc_name and proc_name not in self._cfg.pinned_apps:
                self._cfg.pinned_apps[proc_name] = 1.0
                self._cfg.save()
                self._add_pinned_card(proc_name, exe_path, 1.0)
                self._do_refresh()   # show card immediately if already active

    # ── Hotkeys ────────────────────────────────────────────────────────────

    def _connect_hotkeys(self):
        if not self._hk:
            return
        self._hk.mute_all_triggered.connect(self._on_mute_all_signal)
        self._hk.volume_up_triggered.connect(
            lambda: set_master_volume(min(1.0, get_master_volume() + 0.05))
        )
        self._hk.volume_down_triggered.connect(
            lambda: set_master_volume(max(0.0, get_master_volume() - 0.05))
        )
        self._hk.app_mute_triggered.connect(self._on_app_hotkey_triggered)

    def _on_mute_all_signal(self, new_muted: bool):
        self._act_mute_all.blockSignals(True)
        self._act_mute_all.setChecked(new_muted)
        self._act_mute_all.setText("🔊  Unmute All" if new_muted else "🔇  Mute All")
        self._act_mute_all.blockSignals(False)

    def _on_mute_all_clicked(self, checked: bool):
        from app.audio.session_manager import mute_all_sessions, MuteAllState
        MuteAllState.set(checked)
        mute_all_sessions(checked)
        self._act_mute_all.setText("🔊  Unmute All" if checked else "🔇  Mute All")

    def _on_app_hotkey_changed(self, proc_name: str, hotkey: str, session_id: str):
        if hotkey:
            self._cfg.app_hotkeys[proc_name] = hotkey
        else:
            self._cfg.app_hotkeys.pop(proc_name, None)
        self._cfg.save()
        self._refresh_app_hotkeys()

    def _on_app_hotkey_triggered(self, session_id: str):
        from app.audio.session_manager import toggle_session_mute
        new_muted = toggle_session_mute(session_id)
        card = self._cards.get(session_id)
        if card:
            card.apply_external_mute_toggle(new_muted)

    def _refresh_app_hotkeys(self):
        if not self._hk:
            return
        session_map: Dict[str, str] = {}
        for sid, card in self._cards.items():
            pname = card.process_name
            if pname not in session_map:
                session_map[pname] = sid
        self._hk.register_app_hotkeys(self._cfg.app_hotkeys, session_map)

    # ── Status ─────────────────────────────────────────────────────────────

    def _update_status(self, sessions: List[AudioSession]):
        n = len(self._cards)
        p = len(self._pinned_cards)
        parts = []
        if n:
            parts.append(f"{n} active audio app{'s' if n!=1 else ''}")
        if p:
            parts.append(f"{p} pinned")
        msg = "  •  ".join(parts) if parts else "No audio activity"
        msg += "  •  Event-driven (low CPU)"
        self._status.showMessage(msg)

    # ── Dialogs ────────────────────────────────────────────────────────────

    def _open_test_dialog(self):
        from app.ui.test_dialog import TestDialog
        TestDialog(self).exec()

    def _open_settings(self):
        from app.ui.settings_dialog import SettingsDialog
        from app.ui.styles import get_style
        from PyQt6.QtWidgets import QApplication
        
        dlg = SettingsDialog(self._cfg, self)
        if dlg.exec():
            if self._hk:
                self._hk.register(self._cfg.hotkeys)
                self._refresh_app_hotkeys()
            self._master_card.refresh_devices()
            QApplication.instance().setStyleSheet(get_style(self._cfg.ui_scale))

    # ── Close → tray ───────────────────────────────────────────────────────

    def closeEvent(self, event):
        tray = self.property("tray_icon")
        if tray and tray.isVisible():
            event.ignore()
            self.hide()
            tray.showMessage("Volume Control",
                "Running in system tray. Right-click the icon to exit.",
                QIcon(os.path.join(ASSETS, "icon.png")), 2000)
        else:
            self._shutdown()
            event.accept()

    def _shutdown(self):
        if self._watcher:
            self._watcher.stop()
        if self._hk:
            self._hk.unregister_all()

    def show_window(self):
        self.show(); self.raise_(); self.activateWindow()
