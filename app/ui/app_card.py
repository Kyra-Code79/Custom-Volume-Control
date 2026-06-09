"""
app_card.py — Per-app audio session card widget.

Two modes:
- ACTIVE   : has a live audio session → full slider + mute + hotkey bind
- PINNED   : manually added, no audio yet → greyed, desired-vol slider, remove btn
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app.audio.session_manager import (
    AudioSession, set_session_mute, set_session_volume, toggle_session_mute,
)
from app.audio.icon_extractor import get_app_icon


class _HotkeyCapture(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bind Hotkey")
        self.setFixedSize(320, 160)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        lay = QVBoxLayout(self)
        lay.setSpacing(12)
        lay.setContentsMargins(20, 20, 20, 20)
        lbl = QLabel("Press the key combination to assign,\nthen click OK.\nLeave empty to clear.")
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)
        self._seq = QKeySequenceEdit()
        self._seq.setFixedHeight(36)
        lay.addWidget(self._seq)
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def key_sequence(self) -> str:
        return self._seq.keySequence().toString().lower()


# ─── Active card (has audio session) ──────────────────────────────────────────

class AppCard(QFrame):
    """Live per-session card."""

    volume_changed = pyqtSignal(str, float)
    hotkey_changed = pyqtSignal(str, str, str)   # (proc_name, hotkey, session_id)
    mute_toggled   = pyqtSignal(str, bool)

    def __init__(self, session: AudioSession,
                 current_hotkey: str = "",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("app_card")
        self._session_id   = session.session_id
        self._process_name = session.name
        self._hotkey       = current_hotkey
        self._build_ui(session)

    def _build_ui(self, s: AudioSession):
        self.setFixedHeight(74)
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 0)
        root.setSpacing(12)

        icon = QLabel(); icon.setFixedSize(36, 36); icon.setScaledContents(True)
        icon.setPixmap(get_app_icon(s.exe_path, 36))
        root.addWidget(icon)

        col = QVBoxLayout(); col.setSpacing(1); col.setContentsMargins(0,0,0,0)
        self._name_lbl = QLabel(s.display_name); self._name_lbl.setObjectName("app_name_label")
        self._name_lbl.setMaximumWidth(200)
        col.addWidget(self._name_lbl)
        col.addWidget(_sub(s.name))
        root.addLayout(col, stretch=1)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 100)
        self._slider.setValue(int(s.volume * 100))
        self._slider.setMinimumWidth(140)
        self._slider.valueChanged.connect(self._on_slider)
        root.addWidget(self._slider, stretch=2)

        self._vol_lbl = QLabel(f"{int(s.volume*100)}%")
        self._vol_lbl.setObjectName("vol_pct_label")
        self._vol_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._vol_lbl.setFixedWidth(42)
        root.addWidget(self._vol_lbl)

        self._mute_btn = QPushButton("Unmute" if s.is_muted else "Mute")
        self._mute_btn.setObjectName("mute_btn")
        self._mute_btn.setCheckable(True)
        self._mute_btn.setChecked(s.is_muted)
        self._mute_btn.clicked.connect(self._on_mute)
        root.addWidget(self._mute_btn)

        self._key_btn = QPushButton(self._hotkey or "＋ Key")
        self._key_btn.setObjectName("mute_btn")
        self._key_btn.setToolTip("Assign global hotkey for this app")
        self._key_btn.setFixedWidth(72)
        self._key_btn.clicked.connect(self._on_bind)
        root.addWidget(self._key_btn)

    def _on_slider(self, v):
        self._vol_lbl.setText(f"{v}%")
        set_session_volume(self._session_id, v / 100.0)
        self.volume_changed.emit(self._session_id, v / 100.0)

    def _on_mute(self, checked):
        self._mute_btn.setText("Unmute" if checked else "Mute")
        set_session_mute(self._session_id, checked)
        self.mute_toggled.emit(self._session_id, checked)

    def _on_bind(self):
        dlg = _HotkeyCapture(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._hotkey = dlg.key_sequence()
            self._key_btn.setText(self._hotkey or "＋ Key")
            self.hotkey_changed.emit(self._process_name, self._hotkey, self._session_id)

    def apply_external_mute_toggle(self, muted: bool):
        self._mute_btn.blockSignals(True)
        self._mute_btn.setChecked(muted)
        self._mute_btn.setText("Unmute" if muted else "Mute")
        self._mute_btn.blockSignals(False)

    def update_session(self, s: AudioSession):
        self._name_lbl.setText(s.display_name)
        if not self._slider.isSliderDown():
            self._slider.blockSignals(True)
            self._slider.setValue(int(s.volume * 100))
            self._vol_lbl.setText(f"{int(s.volume*100)}%")
            self._slider.blockSignals(False)
        if self._mute_btn.isChecked() != s.is_muted:
            self._mute_btn.blockSignals(True)
            self._mute_btn.setChecked(s.is_muted)
            self._mute_btn.setText("Unmute" if s.is_muted else "Mute")
            self._mute_btn.blockSignals(False)

    @property
    def session_id(self) -> str: return self._session_id
    @property
    def process_name(self) -> str: return self._process_name


# ─── Pinned card (no active audio session) ────────────────────────────────────

class PinnedCard(QFrame):
    """
    Shown for manually-added apps that aren't currently producing audio.
    Lets the user pre-set a desired volume and remove the pin.
    """

    volume_preset_changed = pyqtSignal(str, float)   # (process_name, desired_vol)
    remove_requested      = pyqtSignal(str)           # (process_name)

    def __init__(self, process_name: str, exe_path: str,
                 desired_volume: float = 1.0,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("app_card")
        self._process_name = process_name
        self._exe_path     = exe_path
        self._desired_vol  = desired_volume
        self._build_ui()

    def _build_ui(self):
        self.setFixedHeight(74)
        # Dim the card visually
        self.setStyleSheet(
            "QFrame#app_card { background-color: #16181f; border-color: #1e2130; }"
        )
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 0, 14, 0)
        root.setSpacing(12)

        icon = QLabel(); icon.setFixedSize(36, 36); icon.setScaledContents(True)
        icon.setPixmap(get_app_icon(self._exe_path, 36))
        root.addWidget(icon)

        col = QVBoxLayout(); col.setSpacing(1); col.setContentsMargins(0,0,0,0)
        name_lbl = QLabel(self._process_name.replace(".exe","").title())
        name_lbl.setObjectName("app_name_label")
        name_lbl.setStyleSheet("color: #64748b;")
        col.addWidget(name_lbl)
        col.addWidget(_sub("⏳  Waiting for audio…"))
        root.addLayout(col, stretch=1)

        # Pre-set volume slider
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 100)
        self._slider.setValue(int(self._desired_vol * 100))
        self._slider.setMinimumWidth(140)
        self._slider.setToolTip("Pre-set volume — applied when app starts audio")
        self._slider.valueChanged.connect(self._on_slider)
        root.addWidget(self._slider, stretch=2)

        self._vol_lbl = QLabel(f"{int(self._desired_vol*100)}%")
        self._vol_lbl.setObjectName("vol_pct_label")
        self._vol_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._vol_lbl.setFixedWidth(42)
        root.addWidget(self._vol_lbl)

        rm_btn = QPushButton("✕ Unpin")
        rm_btn.setObjectName("mute_btn")
        rm_btn.setToolTip("Remove from pinned list")
        rm_btn.clicked.connect(lambda: self.remove_requested.emit(self._process_name))
        root.addWidget(rm_btn)

    def _on_slider(self, v):
        self._vol_lbl.setText(f"{v}%")
        self._desired_vol = v / 100.0
        self.volume_preset_changed.emit(self._process_name, self._desired_vol)

    @property
    def process_name(self) -> str: return self._process_name
    @property
    def desired_volume(self) -> float: return self._desired_vol


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _sub(text: str) -> QLabel:
    lbl = QLabel(text); lbl.setObjectName("subtitle_label")
    return lbl
