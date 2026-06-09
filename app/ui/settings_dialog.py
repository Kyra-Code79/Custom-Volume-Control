"""
settings_dialog.py — Settings panel with tabbed interface.
Tabs: General | Hotkeys | Audio
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import Config, HotkeyConfig
from app.audio.device_manager import get_output_devices


class HotkeyField(QWidget):
    """A line edit that captures a key sequence when the user clicks 'Record'."""

    def __init__(self, current: str, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self._edit = QLineEdit(current)
        self._edit.setReadOnly(True)
        self._edit.setPlaceholderText("(not set)")
        lay.addWidget(self._edit, stretch=1)

        self._rec_btn = QPushButton("Change")
        self._rec_btn.setFixedWidth(72)
        self._rec_btn.clicked.connect(self._start_recording)
        lay.addWidget(self._rec_btn)

        self._recording = False

    def _start_recording(self):
        """Use a simple QKeySequenceEdit popup to capture a new hotkey."""
        dlg = _KeyCaptureDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            seq = dlg.key_sequence()
            if seq:
                self._edit.setText(seq)

    def value(self) -> str:
        return self._edit.text().strip()


class _KeyCaptureDialog(QDialog):
    """Tiny dialog that pops up to capture a single key sequence."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Press a key combination")
        self.setFixedSize(320, 140)
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        lbl = QLabel("Press the key combination you want to assign,\nthen click OK.")
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        self._seq_edit = QKeySequenceEdit()
        self._seq_edit.setFixedHeight(36)
        lay.addWidget(self._seq_edit)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def key_sequence(self) -> str:
        seq = self._seq_edit.keySequence().toString(
        ).lower().replace("+", "+")
        # Convert Qt notation to keyboard library notation
        seq = seq.replace("ctrl", "ctrl").replace("alt", "alt").replace("shift", "shift")
        return seq


class SettingsDialog(QDialog):
    """
    Tabbed settings dialog.
    After the user clicks OK/Apply, call .apply_to(config) to save changes.
    """

    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self._cfg = config
        self.setWindowTitle("Settings — Volume Control")
        self.setMinimumSize(480, 380)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._build_ui()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        tabs = QTabWidget()
        tabs.addTab(self._make_general_tab(), "⚙  General")
        tabs.addTab(self._make_hotkeys_tab(), "⌨  Hotkeys")
        tabs.addTab(self._make_audio_tab(),   "🔊  Audio")
        root.addWidget(tabs, stretch=1)

        # Dialog buttons
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Apply
        )
        btn_box.accepted.connect(self._on_ok)
        btn_box.rejected.connect(self.reject)
        btn_box.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(
            self._on_apply
        )
        root.addWidget(btn_box)

    # ── General tab ────────────────────────────────────────────────────────

    def _make_general_tab(self) -> QWidget:
        from PyQt6.QtWidgets import QComboBox
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(16)

        grp = QGroupBox("Startup")
        grp_lay = QVBoxLayout(grp)
        grp_lay.setSpacing(10)

        self._chk_start_min = QCheckBox("Start minimized to system tray")
        self._chk_start_min.setChecked(self._cfg.start_minimized)
        grp_lay.addWidget(self._chk_start_min)

        self._chk_startup = QCheckBox("Launch automatically when Windows starts")
        self._chk_startup.setChecked(self._cfg.launch_on_startup)
        grp_lay.addWidget(self._chk_startup)

        lay.addWidget(grp)
        
        grp_ui = QGroupBox("Appearance")
        ui_lay = QFormLayout(grp_ui)
        ui_lay.setSpacing(10)
        
        self._combo_scale = QComboBox()
        self._combo_scale.addItem("Small", "small")
        self._combo_scale.addItem("Default (Medium)", "default")
        self._combo_scale.addItem("Large", "large")
        
        idx = self._combo_scale.findData(self._cfg.ui_scale)
        if idx >= 0:
            self._combo_scale.setCurrentIndex(idx)
        else:
            self._combo_scale.setCurrentIndex(1)
            
        ui_lay.addRow("UI Scale / Font Size:", self._combo_scale)
        lay.addWidget(grp_ui)
        
        lay.addStretch()
        return w

    # ── Hotkeys tab ────────────────────────────────────────────────────────

    def _make_hotkeys_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(16)

        info = QLabel(
            "Click <b>Change</b> on any hotkey to rebind it.\n"
            "Hotkeys work system-wide even when the window is minimized."
        )
        info.setWordWrap(True)
        info.setObjectName("subtitle_label")
        lay.addWidget(info)

        grp = QGroupBox("Global Hotkeys")
        form = QFormLayout(grp)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._hk_mute   = HotkeyField(self._cfg.hotkeys.mute_all)
        self._hk_vol_up = HotkeyField(self._cfg.hotkeys.volume_up)
        self._hk_vol_dn = HotkeyField(self._cfg.hotkeys.volume_down)

        form.addRow("Mute / Unmute All:", self._hk_mute)
        form.addRow("Master Volume +5%:", self._hk_vol_up)
        form.addRow("Master Volume −5%:", self._hk_vol_dn)

        lay.addWidget(grp)
        lay.addStretch()
        return w

    # ── Audio tab ──────────────────────────────────────────────────────────

    def _make_audio_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(16)

        grp = QGroupBox("Default Output Device")
        from PyQt6.QtWidgets import QComboBox
        v = QVBoxLayout(grp)

        note = QLabel(
            "Changing the output device here also changes the Windows default "
            "playback device system-wide."
        )
        note.setWordWrap(True)
        note.setObjectName("subtitle_label")
        v.addWidget(note)

        self._dev_combo = QComboBox()
        devices = get_output_devices()
        self._devices = devices
        default_idx = 0
        for i, d in enumerate(devices):
            self._dev_combo.addItem(d.name, userData=d.id)
            if d.is_default:
                default_idx = i
        self._dev_combo.setCurrentIndex(default_idx)
        v.addWidget(self._dev_combo)

        lay.addWidget(grp)
        lay.addStretch()
        return w

    # ── Apply / OK ─────────────────────────────────────────────────────────

    def _on_apply(self):
        self._write_to_config()
        self._cfg.save()

    def _on_ok(self):
        self._on_apply()
        self.accept()

    def _write_to_config(self):
        self._cfg.start_minimized  = self._chk_start_min.isChecked()
        old_startup = self._cfg.launch_on_startup
        new_startup = self._chk_startup.isChecked()
        if old_startup != new_startup:
            self._cfg.set_launch_on_startup(new_startup)

        self._cfg.ui_scale = self._combo_scale.currentData()

        self._cfg.hotkeys = HotkeyConfig(
            mute_all    = self._hk_mute.value(),
            volume_up   = self._hk_vol_up.value(),
            volume_down = self._hk_vol_dn.value(),
        )

        idx = self._dev_combo.currentIndex()
        if 0 <= idx < len(self._devices):
            self._cfg.output_device_id = self._devices[idx].id
