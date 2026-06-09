"""
session_watcher.py — Event-based audio session watcher.

Replaces the 1.5s polling SessionWorker with:
1. IAudioSessionNotification COM callback  →  fires immediately on new session
2. IAudioSessionEvents per-session         →  fires on disconnect
3. A 10-second fallback QTimer             →  safety net for edge cases

CPU usage is near-zero between events.
"""
from __future__ import annotations

import threading
import ctypes
import ctypes.wintypes
from typing import Callable

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from comtypes import COMObject, CLSCTX_ALL
from pycaw.pycaw import (
    AudioUtilities,
    IAudioSessionManager2,
    IAudioSessionNotification,
    IAudioSessionEvents,
    IAudioSessionControl,
    IAudioSessionControl2,
)


# ─── COM: per-session disconnect handler ───────────────────────────────────────

class _SessionEvents(COMObject):
    """Fires on_disconnect when its audio session ends."""
    _com_interfaces_ = [IAudioSessionEvents]

    def __init__(self, on_disconnect: Callable):
        super().__init__()
        self._cb = on_disconnect

    # Required stubs
    def OnDisplayNameChanged(self, *a):    return 0
    def OnIconPathChanged(self, *a):       return 0
    def OnSimpleVolumeChanged(self, *a):   return 0
    def OnChannelVolumeChanged(self, *a):  return 0
    def OnGroupingParamChanged(self, *a):  return 0
    def OnStateChanged(self, *a):          return 0

    def OnSessionDisconnected(self, reason):
        try:
            self._cb()
        except Exception:
            pass
        return 0


# ─── COM: new-session notification ────────────────────────────────────────────

class _NewSessionNotif(COMObject):
    """Fires on_created when Windows starts a new audio session."""
    _com_interfaces_ = [IAudioSessionNotification]

    def __init__(self, on_created: Callable):
        super().__init__()
        self._cb       = on_created
        self._handlers: list = []   # keep references alive

    def OnSessionCreated(self, pNewSession):
        try:
            # Register a disconnect handler on this new session
            ctrl = pNewSession.QueryInterface(IAudioSessionControl)
            evt  = _SessionEvents(self._cb)
            ctrl.RegisterAudioSessionNotification(evt)
            self._handlers.append((ctrl, evt))   # prevent GC
            self._cb()
        except Exception:
            pass
        return 0


# ─── Watcher thread (Windows STA message pump) ────────────────────────────────

class _WatcherThread(threading.Thread):
    """
    Background thread that:
    - Initialises a COM STA apartment
    - Registers IAudioSessionNotification with IAudioSessionManager2
    - Runs a Windows message pump so COM can deliver callbacks
    """

    def __init__(self, on_change: Callable):
        super().__init__(daemon=True, name="AudioSessionWatcher")
        self._on_change = on_change
        self._stop      = threading.Event()
        self._notif     = None
        self._mgr       = None

    def run(self):
        import comtypes
        comtypes.CoInitialize()
        try:
            speakers = AudioUtilities.GetSpeakers()
            asm      = speakers.Activate(
                IAudioSessionManager2._iid_, CLSCTX_ALL, None
            )
            self._mgr  = asm.QueryInterface(IAudioSessionManager2)
            self._notif = _NewSessionNotif(self._on_change)
            self._mgr.RegisterSessionNotification(self._notif)

            # Windows message pump — required for STA COM callbacks
            msg = ctypes.wintypes.MSG()
            while not self._stop.is_set():
                # Wait up to 200 ms for any message / COM callback
                ret = ctypes.windll.user32.MsgWaitForMultipleObjectsEx(
                    0, None, 200, 0x04FF, 0x0004
                )
                while ctypes.windll.user32.PeekMessageW(
                    ctypes.byref(msg), None, 0, 0, 1
                ):
                    ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as e:
            print(f"[SessionWatcher] thread error: {e}")
        finally:
            try:
                if self._mgr and self._notif:
                    self._mgr.UnregisterSessionNotification(self._notif)
            except Exception:
                pass
            comtypes.CoUninitialize()

    def stop(self):
        self._stop.set()


# ─── Public QObject wrapper ────────────────────────────────────────────────────

class SessionWatcher(QObject):
    """
    Emits `sessions_changed` whenever:
    - A new audio session is created (via IAudioSessionNotification)
    - A session disconnects     (via IAudioSessionEvents)
    - The 10-second fallback timer fires

    Connect sessions_changed to your refresh slot.
    Call start() once, stop() on shutdown.
    """

    sessions_changed = pyqtSignal()

    FALLBACK_INTERVAL_MS = 10_000   # 10 s fallback (for edge cases only)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread: _WatcherThread | None = None
        self._timer  = QTimer(self)
        self._timer.setInterval(self.FALLBACK_INTERVAL_MS)
        self._timer.timeout.connect(self.sessions_changed)

    def start(self) -> None:
        # Initial scan
        self.sessions_changed.emit()
        # Start COM watcher thread
        self._thread = _WatcherThread(on_change=self.sessions_changed.emit)
        self._thread.start()
        # Start fallback timer
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        if self._thread:
            self._thread.stop()
            self._thread = None
