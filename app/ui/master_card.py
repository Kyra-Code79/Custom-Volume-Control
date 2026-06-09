"""
master_card.py — Master volume card shown at the top of the main window.
Contains: system volume slider, mute button, and output device selector.
"""
from __future__ import annotations

from typing import List

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app.audio.session_manager import (
    get_master_mute,
    get_master_volume,
    set_master_mute,
    set_master_volume,
)
from app.audio.device_manager import AudioDevice, get_output_devices, set_default_device, get_default_output


class MasterCard(QFrame):
    """
    Top-level card showing master system volume and output device selector.
    """

    device_changed = pyqtSignal(str)  # device_id

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("master_card")
        self._muted = False
        self._devices: List[AudioDevice] = []
        self._build_ui()
        self._load_devices()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # Row 1: Title + device dropdown
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setSpacing(2)
        title = QLabel("🔊  Master Volume")
        title.setObjectName("title_label")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        sub = QLabel("System output")
        sub.setObjectName("subtitle_label")
        left_col.addWidget(title)
        left_col.addWidget(sub)
        top_row.addLayout(left_col, stretch=1)

        # Output device dropdown
        dev_col = QVBoxLayout()
        dev_col.setSpacing(4)
        dev_lbl = QLabel("Output Device")
        dev_lbl.setObjectName("subtitle_label")
        self._device_combo = QComboBox()
        self._device_combo.currentIndexChanged.connect(self._on_device_changed)
        dev_col.addWidget(dev_lbl)
        dev_col.addWidget(self._device_combo)
        top_row.addLayout(dev_col)

        root.addLayout(top_row)

        # Row 2: Slider + % + mute
        slider_row = QHBoxLayout()
        slider_row.setSpacing(12)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 100)
        self._slider.setValue(int(get_master_volume() * 100))
        self._slider.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self._slider.valueChanged.connect(self._on_slider_changed)
        slider_row.addWidget(self._slider, stretch=1)

        self._vol_lbl = QLabel(f"{self._slider.value()}%")
        self._vol_lbl.setObjectName("vol_pct_label")
        self._vol_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._vol_lbl.setFixedWidth(44)
        slider_row.addWidget(self._vol_lbl)

        self._muted = get_master_mute()
        self._mute_btn = QPushButton("Unmute" if self._muted else "Mute")
        self._mute_btn.setObjectName("mute_btn")
        self._mute_btn.setCheckable(True)
        self._mute_btn.setChecked(self._muted)
        self._mute_btn.clicked.connect(self._on_mute_clicked)
        slider_row.addWidget(self._mute_btn)

        root.addLayout(slider_row)

    # ── Device loading ─────────────────────────────────────────────────────

    def _load_devices(self) -> None:
        self._device_combo.blockSignals(True)
        self._device_combo.clear()
        self._devices = get_output_devices()
        default_idx = 0
        for i, dev in enumerate(self._devices):
            self._device_combo.addItem(dev.name, userData=dev.id)
            if dev.is_default:
                default_idx = i
        self._device_combo.setCurrentIndex(default_idx)
        self._device_combo.blockSignals(False)

    def refresh_devices(self) -> None:
        self._load_devices()

    # ── Slots ──────────────────────────────────────────────────────────────

    def _on_slider_changed(self, value: int) -> None:
        self._vol_lbl.setText(f"{value}%")
        set_master_volume(value / 100.0)

    def _on_mute_clicked(self, checked: bool) -> None:
        self._muted = checked
        self._mute_btn.setText("Unmute" if checked else "Mute")
        set_master_mute(checked)

    def _on_device_changed(self, index: int) -> None:
        if 0 <= index < len(self._devices):
            dev_id = self._devices[index].id
            set_default_device(dev_id)
            self.device_changed.emit(dev_id)

    # ── Public update ──────────────────────────────────────────────────────

    def update_master(self, volume: float, muted: bool) -> None:
        """Called by the polling thread to refresh displayed values."""
        if not self._slider.isSliderDown():
            self._slider.blockSignals(True)
            self._slider.setValue(int(volume * 100))
            self._vol_lbl.setText(f"{int(volume * 100)}%")
            self._slider.blockSignals(False)

        if self._mute_btn.isChecked() != muted:
            self._mute_btn.blockSignals(True)
            self._mute_btn.setChecked(muted)
            self._mute_btn.setText("Unmute" if muted else "Mute")
            self._mute_btn.blockSignals(False)
