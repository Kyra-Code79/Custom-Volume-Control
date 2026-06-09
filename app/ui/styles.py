"""
styles.py — Central dark-theme QSS stylesheet for Volume Control.
"""

def get_style(ui_scale: str = "default") -> str:
    # Base sizes for Small, Default, Large
    if ui_scale == "small":
        base = 14
    elif ui_scale == "large":
        base = 18
    else:
        base = 16

    xs = max(9, base - 2)    # 10, 12, 14
    sm = max(10, base - 1)   # 11, 13, 15
    md = base                # 12, 14, 16
    lg = base + 1            # 13, 15, 17
    xl = base + 9            # 21, 23, 25

    return f"""
/* ── Global ─────────────────────────────────────────── */
QMainWindow, QDialog {{
    background-color: #111318;
    color: #e2e8f0;
}}

QWidget {{
    font-family: "Segoe UI", sans-serif;
    font-size: {md}px;
    color: #e2e8f0;
    background-color: transparent;
}}

/* ── Scrollbars ──────────────────────────────────────── */
QScrollBar:vertical {{
    background: #1a1d24;
    width: 8px;
    border-radius: 4px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: #3d4252;
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #7c3aed;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: #1a1d24;
    height: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal {{
    background: #3d4252;
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #7c3aed;
}}

/* ── Sliders ─────────────────────────────────────────── */
QSlider::groove:horizontal {{
    border: none;
    height: 6px;
    background: #2a2d38;
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #7c3aed,
        stop:1 #06b6d4
    );
    border-radius: 3px;
}}
QSlider::add-page:horizontal {{
    background: #2a2d38;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #ffffff;
    border: 2px solid #7c3aed;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: #7c3aed;
    border-color: #06b6d4;
}}
QSlider::handle:horizontal:pressed {{
    background: #06b6d4;
    border-color: #06b6d4;
}}

/* ── Buttons ─────────────────────────────────────────── */
QPushButton {{
    background-color: #1e2130;
    color: #e2e8f0;
    border: 1px solid #2e3347;
    border-radius: 8px;
    padding: 6px 16px;
    font-size: {sm}px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: #262a3d;
    border-color: #7c3aed;
    color: #ffffff;
}}
QPushButton:pressed {{
    background-color: #7c3aed;
    border-color: #7c3aed;
    color: #ffffff;
}}
QPushButton:checked {{
    background-color: #7c3aed;
    border-color: #7c3aed;
    color: #ffffff;
}}
QPushButton#mute_btn {{
    border-radius: 6px;
    padding: 4px 10px;
    font-size: {xs}px;
    min-width: 50px;
}}
QPushButton#mute_btn:checked {{
    background-color: #dc2626;
    border-color: #dc2626;
}}
QPushButton#accent_btn {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #7c3aed, stop:1 #06b6d4
    );
    border: none;
    color: white;
    font-weight: 600;
}}
QPushButton#accent_btn:hover {{
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 #6d28d9, stop:1 #0891b2
    );
}}

/* ── Labels ──────────────────────────────────────────── */
QLabel#title_label {{
    font-size: {xl}px;
    font-weight: 700;
    color: #f1f5f9;
    letter-spacing: 0.5px;
}}
QLabel#subtitle_label {{
    font-size: {xs}px;
    color: #64748b;
    font-weight: 400;
}}
QLabel#vol_pct_label {{
    font-size: {sm}px;
    font-weight: 600;
    color: #94a3b8;
    min-width: 38px;
}}
QLabel#app_name_label {{
    font-size: {md}px;
    font-weight: 500;
    color: #e2e8f0;
}}
QLabel#section_label {{
    font-size: {xs}px;
    font-weight: 600;
    color: #64748b;
    letter-spacing: 1px;
    text-transform: uppercase;
}}

/* ── Cards ───────────────────────────────────────────── */
QFrame#app_card {{
    background-color: #1c1f26;
    border: 1px solid #262a38;
    border-radius: 12px;
}}
QFrame#app_card:hover {{
    border-color: #3d4152;
    background-color: #1e2130;
}}
QFrame#master_card {{
    background-color: #161921;
    border: 1px solid #7c3aed55;
    border-radius: 14px;
}}

/* ── Toolbar ─────────────────────────────────────────── */
QToolBar {{
    background-color: #111318;
    border: none;
    spacing: 6px;
    padding: 6px 12px;
}}
QToolBar QToolButton {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 4px 8px;
    color: #94a3b8;
    font-size: {sm}px;
}}
QToolBar QToolButton:hover {{
    background-color: #1e2130;
    color: #e2e8f0;
}}

/* ── ComboBox ────────────────────────────────────────── */
QComboBox {{
    background-color: #1e2130;
    border: 1px solid #2e3347;
    border-radius: 8px;
    padding: 5px 10px;
    color: #e2e8f0;
    font-size: {sm}px;
    min-width: 180px;
}}
QComboBox:hover {{
    border-color: #7c3aed;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #2e3347;
    border-radius: 0 8px 8px 0;
}}
QComboBox QAbstractItemView {{
    background-color: #1a1d24;
    border: 1px solid #2e3347;
    border-radius: 8px;
    color: #e2e8f0;
    selection-background-color: #7c3aed;
    selection-color: #ffffff;
    padding: 4px;
}}

/* ── Tab widget (settings) ───────────────────────────── */
QTabWidget::pane {{
    background-color: #111318;
    border: 1px solid #1e2130;
    border-radius: 10px;
    top: -1px;
}}
QTabBar::tab {{
    background: #1c1f26;
    border: 1px solid #262a38;
    border-bottom: none;
    padding: 8px 20px;
    border-radius: 8px 8px 0 0;
    color: #64748b;
    font-size: {sm}px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background: #111318;
    color: #e2e8f0;
    border-bottom: 2px solid #7c3aed;
}}
QTabBar::tab:hover:!selected {{
    color: #94a3b8;
    background: #1e2130;
}}

/* ── CheckBox ────────────────────────────────────────── */
QCheckBox {{
    spacing: 10px;
    font-size: {md}px;
    color: #cbd5e1;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid #3d4152;
    background: #1e2130;
}}
QCheckBox::indicator:checked {{
    background: #7c3aed;
    border-color: #7c3aed;
    image: url(none);
}}
QCheckBox::indicator:hover {{
    border-color: #7c3aed;
}}

/* ── LineEdit ────────────────────────────────────────── */
QLineEdit {{
    background-color: #1e2130;
    border: 1px solid #2e3347;
    border-radius: 8px;
    padding: 6px 12px;
    color: #e2e8f0;
    font-size: {sm}px;
}}
QLineEdit:focus {{
    border-color: #7c3aed;
}}
QLineEdit[readOnly="true"] {{
    color: #94a3b8;
    background-color: #161921;
}}

/* ── Status bar ──────────────────────────────────────── */
QStatusBar {{
    background-color: #0d0f14;
    color: #475569;
    font-size: {xs}px;
    border-top: 1px solid #1e2130;
}}

/* ── Separator ───────────────────────────────────────── */
QFrame[frameShape="4"],   /* HLine */
QFrame[frameShape="5"] {{  /* VLine */
    color: #1e2130;
}}

/* ── Dialog buttons ──────────────────────────────────── */
QDialogButtonBox QPushButton {{
    min-width: 80px;
}}
"""

