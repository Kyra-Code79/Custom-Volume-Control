"""
test_dialog.py — Speaker output test and microphone input level dialog.

Changes vs previous:
- SpeakerTab / MicTab enumerate devices via device_manager (which already
  resolves sounddevice indices), so Play passes sd_index directly — no
  name-matching required.
- ToneWorker uses play_test_tone(device_index=<int>) instead of a name.
- MicTab passes sd_index to MicLevelMonitor.
"""
from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.audio.device_manager import AudioDevice, get_output_devices, get_input_devices
from app.audio.test_audio import play_test_tone, MicLevelMonitor


# ─── Level Meter ───────────────────────────────────────────────────────────────

class LevelMeter(QWidget):
    """Horizontal segmented LED-style level meter (green → yellow → red)."""

    def __init__(self, num_segments: int = 32, parent=None):
        super().__init__(parent)
        self._segments = num_segments
        self._level    = 0.0
        self._peak     = 0.0
        self._peak_hold = 0
        self.setMinimumHeight(28)
        self.setMinimumWidth(200)

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, level))
        if self._level >= self._peak:
            self._peak      = self._level
            self._peak_hold = 45
        else:
            if self._peak_hold > 0:
                self._peak_hold -= 1
            else:
                self._peak = max(0.0, self._peak - 0.02)
        self.update()

    def reset(self) -> None:
        self._level = 0.0
        self._peak  = 0.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, n = self.width(), self.height(), self._segments
        gap   = 3
        seg_w = (w - gap * (n - 1)) / n
        active   = int(self._level * n)
        peak_seg = int(self._peak  * n)
        for i in range(n):
            ratio = i / n
            if ratio < 0.60:
                color = QColor(34,  197, 94)   # green
            elif ratio < 0.80:
                color = QColor(234, 179, 8)    # yellow
            else:
                color = QColor(239, 68,  68)   # red

            if i < active or i == peak_seg:
                p.setBrush(color)
            else:
                dim = QColor(color); dim.setAlpha(40)
                p.setBrush(dim)
            p.setPen(Qt.PenStyle.NoPen)
            x = int(i * (seg_w + gap))
            p.drawRoundedRect(x, 4, int(seg_w), h - 8, 2, 2)
        p.end()


# ─── Tone worker ───────────────────────────────────────────────────────────────

class ToneWorker(QThread):
    finished = pyqtSignal()

    def __init__(self, freq: float, sd_index: int, parent=None):
        super().__init__(parent)
        self._freq     = freq
        self._sd_index = sd_index  # -1 means sounddevice default

    def run(self):
        play_test_tone(
            frequency    = self._freq,
            duration     = 2.0,
            volume       = 0.7,
            device_index = self._sd_index if self._sd_index >= 0 else None,
        )
        self.finished.emit()


# ─── Speaker Tab ───────────────────────────────────────────────────────────────

class SpeakerTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._devices: List[AudioDevice] = []
        self._worker: Optional[ToneWorker] = None
        self._anim   = QTimer(self)
        self._anim.setInterval(55)
        self._anim.timeout.connect(self._tick)
        self._anim_lvl = 0.0
        self._anim_up  = True
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(14)

        info = QLabel(
            "Select an output device and click <b>Play Test Tone</b>. "
            "You should hear a 440 Hz sine wave for 2 seconds."
        )
        info.setWordWrap(True)
        info.setObjectName("subtitle_label")
        lay.addWidget(info)

        grp = QGroupBox("Output Device")
        gv  = QVBoxLayout(grp)
        self._dev_combo = QComboBox()
        self._load_devices()
        gv.addWidget(self._dev_combo)
        lay.addWidget(grp)

        grp2 = QGroupBox("Signal  (animated while playing)")
        gv2  = QVBoxLayout(grp2)
        self._meter = LevelMeter(parent=self)
        gv2.addWidget(self._meter)
        lay.addWidget(grp2)

        # Status
        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("subtitle_label")
        self._status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._status_lbl)

        # Buttons
        row = QHBoxLayout()
        self._btn_440 = QPushButton("▶  440 Hz  (Concert A)")
        self._btn_440.setObjectName("accent_btn")
        self._btn_440.clicked.connect(lambda: self._play(440))
        row.addWidget(self._btn_440)

        self._btn_880 = QPushButton("▶  880 Hz  (High)")
        self._btn_880.clicked.connect(lambda: self._play(880))
        row.addWidget(self._btn_880)

        self._btn_220 = QPushButton("▶  220 Hz  (Low)")
        self._btn_220.clicked.connect(lambda: self._play(220))
        row.addWidget(self._btn_220)

        lay.addLayout(row)
        lay.addStretch()

    def _load_devices(self):
        self._dev_combo.clear()
        self._devices = get_output_devices()
        default_idx = 0
        for i, d in enumerate(self._devices):
            label = f"{'★ ' if d.is_default else ''}{d.name}"
            self._dev_combo.addItem(label, userData=d.sd_index)
            if d.is_default:
                default_idx = i
        self._dev_combo.setCurrentIndex(default_idx)

    def _play(self, freq: float):
        if self._worker and self._worker.isRunning():
            return
        idx = self._dev_combo.currentIndex()
        sd_index = self._devices[idx].sd_index if 0 <= idx < len(self._devices) else -1
        dev_name = self._devices[idx].name if 0 <= idx < len(self._devices) else "default"

        self._status_lbl.setText(f"Playing {int(freq)} Hz on:  {dev_name} …")
        self._worker = ToneWorker(freq, sd_index, self)
        self._worker.finished.connect(self._done)
        self._worker.start()
        for btn in (self._btn_440, self._btn_880, self._btn_220):
            btn.setEnabled(False)
        self._anim_lvl = 0.0
        self._anim_up  = True
        self._anim.start()

    def _tick(self):
        step = 0.06
        if self._anim_up:
            self._anim_lvl = min(0.88, self._anim_lvl + step)
            if self._anim_lvl >= 0.88: self._anim_up = False
        else:
            self._anim_lvl = max(0.08, self._anim_lvl - step * 0.4)
            if self._anim_lvl <= 0.08: self._anim_up = True
        self._meter.set_level(self._anim_lvl)

    def _done(self):
        self._anim.stop()
        self._meter.reset()
        self._status_lbl.setText("Done.")
        for btn in (self._btn_440, self._btn_880, self._btn_220):
            btn.setEnabled(True)

    def refresh(self):
        self._load_devices()


# ─── Microphone Tab ────────────────────────────────────────────────────────────

class MicTab(QWidget):
    _level_sig = pyqtSignal(float)   # cross-thread signal

    def __init__(self, parent=None):
        super().__init__(parent)
        self._devices: List[AudioDevice] = []
        self._monitor: Optional[MicLevelMonitor] = None
        self._level_sig.connect(self._update_meter)
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(14)

        info = QLabel(
            "Select a microphone and click <b>Start</b>. "
            "Speak or make noise to see your input level in real time."
        )
        info.setWordWrap(True)
        info.setObjectName("subtitle_label")
        lay.addWidget(info)

        grp = QGroupBox("Input Device  (Microphone)")
        gv  = QVBoxLayout(grp)
        self._dev_combo = QComboBox()
        self._load_devices()
        gv.addWidget(self._dev_combo)
        lay.addWidget(grp)

        grp2 = QGroupBox("Input Level")
        gv2  = QVBoxLayout(grp2)
        self._meter = LevelMeter(parent=self)
        gv2.addWidget(self._meter)
        self._pct_lbl = QLabel("0 %")
        self._pct_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pct_lbl.setObjectName("vol_pct_label")
        gv2.addWidget(self._pct_lbl)
        lay.addWidget(grp2)

        row = QHBoxLayout()
        self._start_btn = QPushButton("▶  Start Monitoring")
        self._start_btn.setObjectName("accent_btn")
        self._start_btn.clicked.connect(self._start)
        row.addWidget(self._start_btn)

        self._stop_btn = QPushButton("■  Stop")
        self._stop_btn.clicked.connect(self._stop)
        self._stop_btn.setEnabled(False)
        row.addWidget(self._stop_btn)

        lay.addLayout(row)
        lay.addStretch()

    def _load_devices(self):
        self._dev_combo.clear()
        self._devices = get_input_devices()
        default_idx = 0
        for i, d in enumerate(self._devices):
            label = f"{'★ ' if d.is_default else ''}{d.name}"
            self._dev_combo.addItem(label, userData=d.sd_index)
            if d.is_default:
                default_idx = i
        self._dev_combo.setCurrentIndex(default_idx)

    def _start(self):
        self._stop()
        idx = self._dev_combo.currentIndex()
        sd_index = self._devices[idx].sd_index if 0 <= idx < len(self._devices) else -1
        self._monitor = MicLevelMonitor(
            device_index = sd_index if sd_index >= 0 else None,
            callback     = lambda lvl: self._level_sig.emit(lvl),
        )
        self._monitor.start()
        self._start_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)

    def _stop(self):
        if self._monitor:
            self._monitor.stop()
            self._monitor = None
        self._meter.reset()
        self._pct_lbl.setText("0 %")
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)

    def _update_meter(self, level: float):
        self._meter.set_level(level)
        self._pct_lbl.setText(f"{int(level * 100)} %")

    def refresh(self):
        was_running = self._monitor is not None
        self._stop()
        self._load_devices()


# ─── Main Dialog ───────────────────────────────────────────────────────────────

class TestDialog(QDialog):
    """Speaker output test + microphone input level dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Audio Test — Volume Control")
        self.setMinimumSize(540, 440)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._build_ui()

    def _build_ui(self):
        from PyQt6.QtWidgets import QTabWidget
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        tabs = QTabWidget()
        self._speaker_tab = SpeakerTab()
        self._mic_tab     = MicTab()
        tabs.addTab(self._speaker_tab, "🔊  Speaker Output")
        tabs.addTab(self._mic_tab,     "🎙  Microphone Input")
        lay.addWidget(tabs)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        lay.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)

    def closeEvent(self, event):
        self._mic_tab._stop()
        super().closeEvent(event)
