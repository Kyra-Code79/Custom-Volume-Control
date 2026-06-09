"""
hotkeys.py — Global hotkey manager.

Fixes vs v1:
- mute_all_triggered now emits the NEW mute state (bool) instead of nothing,
  so the UI can sync its button appearance without guessing.
- Per-app hotkeys: register_app_hotkey(hotkey, session_id) registers a key
  that toggles mute on a single audio session.
- All app hotkeys are tracked separately so they can be cleared without
  touching the global hotkeys.
"""
from __future__ import annotations

from typing import Dict

import keyboard
from PyQt6.QtCore import QObject, pyqtSignal

from app.config import HotkeyConfig


class HotkeyManager(QObject):
    """
    Manages global hotkeys. Emits Qt signals so the UI stays in sync
    even when hotkeys are triggered from outside the window.
    """

    # Global hotkey signals
    mute_all_triggered    = pyqtSignal(bool)   # new muted state
    volume_up_triggered   = pyqtSignal()
    volume_down_triggered = pyqtSignal()

    # Per-app hotkey signal — emits the session_id that was toggled
    app_mute_triggered    = pyqtSignal(str)    # session_id

    STEP = 0.05  # 5 % per volume-up/down press

    def __init__(self, parent=None):
        super().__init__(parent)
        self._global_registered: list[str]   = []
        self._app_registered:    list[str]   = []
        # Maps hotkey combo -> session_id for per-app hotkeys
        self._app_hotkey_map: Dict[str, str] = {}
        # Internal toggle state for mute-all (mirrors MuteAllState)
        self._all_muted = False

    # ── Global hotkeys ──────────────────────────────────────────────────────

    def register(self, hk_config: HotkeyConfig) -> None:
        """Unregister existing global hotkeys and register from hk_config."""
        self._unregister_global()

        bindings = [
            (hk_config.mute_all,    self._on_mute_all),
            (hk_config.volume_up,   self._on_vol_up),
            (hk_config.volume_down, self._on_vol_down),
        ]

        for combo, handler in bindings:
            if not combo:
                continue
            try:
                keyboard.add_hotkey(combo, handler, suppress=False)
                self._global_registered.append(combo)
            except Exception as e:
                print(f"[HotkeyManager] Could not register '{combo}': {e}")

    def _unregister_global(self) -> None:
        for combo in self._global_registered:
            try:
                keyboard.remove_hotkey(combo)
            except Exception:
                pass
        self._global_registered.clear()

    # ── Per-app hotkeys ─────────────────────────────────────────────────────

    def register_app_hotkeys(self, app_hotkeys: Dict[str, str],
                              session_map: Dict[str, str]) -> None:
        """
        Register per-app hotkeys.
        app_hotkeys : {process_name -> hotkey_combo}
        session_map : {process_name -> session_id}   (current sessions)
        """
        self._unregister_app()
        self._app_hotkey_map = {}

        for proc_name, combo in app_hotkeys.items():
            if not combo:
                continue
            # Find which session_id corresponds to this process
            session_id = session_map.get(proc_name)
            if not session_id:
                continue
            # Avoid collision with global hotkeys
            if combo in self._global_registered:
                print(f"[HotkeyManager] '{combo}' already used as global hotkey, skip")
                continue
            try:
                def _make_handler(sid):
                    def _fn():
                        self.app_mute_triggered.emit(sid)
                    return _fn
                keyboard.add_hotkey(combo, _make_handler(session_id), suppress=False)
                self._app_registered.append(combo)
                self._app_hotkey_map[combo] = session_id
            except Exception as e:
                print(f"[HotkeyManager] Could not register app hotkey '{combo}': {e}")

    def _unregister_app(self) -> None:
        for combo in self._app_registered:
            try:
                keyboard.remove_hotkey(combo)
            except Exception:
                pass
        self._app_registered.clear()
        self._app_hotkey_map.clear()

    def unregister_all(self) -> None:
        self._unregister_global()
        self._unregister_app()

    # ── Internal handlers ───────────────────────────────────────────────────

    def _on_mute_all(self):
        from app.audio.session_manager import toggle_mute_all
        new_state = toggle_mute_all()
        self._all_muted = new_state
        self.mute_all_triggered.emit(new_state)

    def _on_vol_up(self):
        self.volume_up_triggered.emit()

    def _on_vol_down(self):
        self.volume_down_triggered.emit()
