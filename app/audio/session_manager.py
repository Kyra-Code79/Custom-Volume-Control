"""
session_manager.py — Wraps pycaw to list/control per-app audio sessions.

Key design change vs v1:
- Sessions are keyed by `session_id` (pycaw Identifier string), NOT pid.
  This allows multiple browser tabs (same PID, different sessions) to each
  get their own card.
- `MuteAllState` tracks the global mute-all toggle so Ctrl+Alt+M reliably
  toggles between muted and unmuted.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from PyQt6.QtCore import QThread, pyqtSignal

from pycaw.pycaw import (
    AudioUtilities,
    IAudioEndpointVolume,
    ISimpleAudioVolume,
)
from comtypes import CLSCTX_ALL
import psutil


# ─── AudioSession dataclass ────────────────────────────────────────────────────

@dataclass
class AudioSession:
    session_id: str   # unique per audio session (pycaw Identifier)
    pid: int
    name: str         # process name e.g. "firefox.exe"
    display_name: str # e.g. "Mozilla Firefox (Tab 2)"
    exe_path: str
    volume: float     # 0.0 – 1.0
    is_muted: bool


# ─── Display name helpers ──────────────────────────────────────────────────────

_DISPLAY_NAMES: dict[str, str] = {
    "chrome.exe":    "Google Chrome",
    "firefox.exe":   "Mozilla Firefox",
    "msedge.exe":    "Microsoft Edge",
    "opera.exe":     "Opera",
    "brave.exe":     "Brave",
    "spotify.exe":   "Spotify",
    "discord.exe":   "Discord",
    "vlc.exe":       "VLC Media Player",
    "mpc-hc64.exe":  "MPC-HC",
    "mpc-hc.exe":    "MPC-HC",
    "wmplayer.exe":  "Windows Media Player",
    "steam.exe":     "Steam",
    "itunes.exe":    "iTunes",
    "slack.exe":     "Slack",
    "teams.exe":     "Microsoft Teams",
    "zoom.exe":      "Zoom",
    "skype.exe":     "Skype",
    "obs64.exe":     "OBS Studio",
    "obs32.exe":     "OBS Studio",
    "foobar2000.exe":"foobar2000",
    "winamp.exe":    "Winamp",
    "aimp.exe":      "AIMP",
}

def _friendly_name(proc_name: str) -> str:
    return _DISPLAY_NAMES.get(proc_name.lower(),
                              proc_name.replace(".exe", "").title())


# ─── Global mute-all state tracker ────────────────────────────────────────────

class MuteAllState:
    """Tracks the mute-all toggle so we can properly invert it each press."""
    _muted: bool = False

    @classmethod
    def toggle(cls) -> bool:
        cls._muted = not cls._muted
        return cls._muted

    @classmethod
    def set(cls, value: bool) -> None:
        cls._muted = value

    @classmethod
    def is_muted(cls) -> bool:
        return cls._muted


# ─── Session enumeration ───────────────────────────────────────────────────────

def get_all_sessions() -> List[AudioSession]:
    """
    Return a snapshot of all current audio sessions.
    Multiple sessions from the same PID (e.g. browser tabs) each get a
    separate AudioSession with a unique `session_id`.
    """
    sessions: List[AudioSession] = []
    # Track how many sessions per PID for labelling sub-sessions
    pid_counts: Dict[int, int] = {}

    try:
        raw = AudioUtilities.GetAllSessions()
        for s in raw:
            if not s.Process:
                continue
            try:
                proc = s.Process
                pid  = proc.pid
                name = proc.name()

                exe_path = ""
                try:
                    exe_path = proc.exe()
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    pass

                # Unique identifier for this audio session
                try:
                    sid = s.Identifier
                except Exception:
                    sid = f"{pid}_{name}"

                vol_ctrl = s._ctl.QueryInterface(ISimpleAudioVolume)
                volume   = vol_ctrl.GetMasterVolume()
                muted    = bool(vol_ctrl.GetMute())

                # Build display name; append tab number when multiple sessions
                base_name = _friendly_name(name)
                pid_counts[pid] = pid_counts.get(pid, 0) + 1
                tab_n = pid_counts[pid]
                # We'll fix the label below after counting all sessions
                sessions.append(
                    AudioSession(
                        session_id=sid,
                        pid=pid,
                        name=name,
                        display_name=base_name,   # placeholder
                        exe_path=exe_path,
                        volume=volume,
                        is_muted=muted,
                    )
                )
            except Exception:
                continue

    except Exception as e:
        print(f"[SessionManager] Error getting sessions: {e}")
        return sessions

    # Second pass: label sub-sessions (browser tabs etc.)
    pid_seen: Dict[int, int] = {}
    for sess in sessions:
        pid_seen[sess.pid] = pid_seen.get(sess.pid, 0) + 1

    pid_counter: Dict[int, int] = {}
    for sess in sessions:
        count = pid_seen[sess.pid]
        if count > 1:
            pid_counter[sess.pid] = pid_counter.get(sess.pid, 0) + 1
            base = _friendly_name(sess.name)
            sess.display_name = f"{base}  —  Tab {pid_counter[sess.pid]}"
        else:
            sess.display_name = _friendly_name(sess.name)

    return sessions


# ─── Per-session controls (keyed by session_id) ────────────────────────────────

def _find_raw_session(session_id: str):
    """Find the raw pycaw session object matching a session_id."""
    try:
        for s in AudioUtilities.GetAllSessions():
            if not s.Process:
                continue
            try:
                sid = s.Identifier
            except Exception:
                sid = f"{s.Process.pid}_{s.Process.name()}"
            if sid == session_id:
                return s
    except Exception:
        pass
    return None


def set_session_volume(session_id: str, level: float) -> None:
    level = max(0.0, min(1.0, level))
    s = _find_raw_session(session_id)
    if s:
        try:
            s._ctl.QueryInterface(ISimpleAudioVolume).SetMasterVolume(level, None)
        except Exception as e:
            print(f"[SessionManager] set_session_volume: {e}")


def set_session_mute(session_id: str, muted: bool) -> None:
    s = _find_raw_session(session_id)
    if s:
        try:
            s._ctl.QueryInterface(ISimpleAudioVolume).SetMute(muted, None)
        except Exception as e:
            print(f"[SessionManager] set_session_mute: {e}")


def toggle_session_mute(session_id: str) -> bool:
    """Toggle mute on a single session; returns new muted state."""
    s = _find_raw_session(session_id)
    if s:
        try:
            vol = s._ctl.QueryInterface(ISimpleAudioVolume)
            new_state = not bool(vol.GetMute())
            vol.SetMute(new_state, None)
            return new_state
        except Exception as e:
            print(f"[SessionManager] toggle_session_mute: {e}")
    return False


# ─── Master volume ─────────────────────────────────────────────────────────────

def _endpoint_volume():
    devices = AudioUtilities.GetSpeakers()
    iface   = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return iface.QueryInterface(IAudioEndpointVolume)


def get_master_volume() -> float:
    try:
        return _endpoint_volume().GetMasterVolumeLevelScalar()
    except Exception:
        return 1.0


def set_master_volume(level: float) -> None:
    level = max(0.0, min(1.0, level))
    try:
        _endpoint_volume().SetMasterVolumeLevelScalar(level, None)
    except Exception as e:
        print(f"[SessionManager] set_master_volume: {e}")


def get_master_mute() -> bool:
    try:
        return bool(_endpoint_volume().GetMute())
    except Exception:
        return False


def set_master_mute(muted: bool) -> None:
    try:
        _endpoint_volume().SetMute(muted, None)
    except Exception as e:
        print(f"[SessionManager] set_master_mute: {e}")


# ─── Mute-all (uses MuteAllState for proper toggle) ────────────────────────────

def mute_all_sessions(muted: bool) -> None:
    """Mute or unmute ALL active audio sessions + master."""
    MuteAllState.set(muted)
    try:
        for s in AudioUtilities.GetAllSessions():
            if s.Process:
                try:
                    s._ctl.QueryInterface(ISimpleAudioVolume).SetMute(muted, None)
                except Exception:
                    pass
    except Exception as e:
        print(f"[SessionManager] mute_all: {e}")
    set_master_mute(muted)


def toggle_mute_all() -> bool:
    """Toggle the mute-all state; returns the new state (True = muted)."""
    new_state = MuteAllState.toggle()
    mute_all_sessions(new_state)
    return new_state


# ─── Background polling thread ─────────────────────────────────────────────────

class SessionWorker(QThread):
    """Polls audio sessions every POLL_INTERVAL ms and emits updates."""

    sessions_updated = pyqtSignal(list)        # List[AudioSession]
    master_updated   = pyqtSignal(float, bool) # volume, is_muted
    POLL_INTERVAL_MS = 1500

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_event = threading.Event()

    def run(self):
        import comtypes
        comtypes.CoInitialize()
        while not self._stop_event.is_set():
            try:
                sessions = get_all_sessions()
                self.sessions_updated.emit(sessions)
                mv = get_master_volume()
                mm = get_master_mute()
                self.master_updated.emit(mv, mm)
            except Exception as e:
                print(f"[SessionWorker] poll error: {e}")
            self._stop_event.wait(self.POLL_INTERVAL_MS / 1000)
        comtypes.CoUninitialize()

    def stop(self):
        self._stop_event.set()
        self.wait()
