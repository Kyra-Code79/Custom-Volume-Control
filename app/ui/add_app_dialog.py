"""
add_app_dialog.py — Dialog to manually pin an application to the volume list.

Two ways to add:
1. Pick from running processes (filtered list)
2. Browse for any .exe file
"""
from __future__ import annotations

import os
from typing import Optional, Tuple

import psutil
from PyQt6.QtCore import Qt, QSortFilterProxyModel, QTimer
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)


class AddAppDialog(QDialog):
    """
    Returns (process_name, exe_path) via .result_process() after accept().
    process_name: e.g. "spotify.exe"
    exe_path    : e.g. "C:\\...\\Spotify.exe"  (may be "" if browsed by name only)
    """

    def __init__(self, already_pinned: set[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Application — Volume Control")
        self.setMinimumSize(520, 460)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self._already_pinned = already_pinned
        self._selected_name  = ""
        self._selected_path  = ""
        self._build_ui()
        self._populate()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # Info
        info = QLabel(
            "Select a running process <b>or</b> browse for an .exe file.\n"
            "The app will appear in your volume list even when not playing audio."
        )
        info.setWordWrap(True)
        info.setObjectName("subtitle_label")
        lay.addWidget(info)

        # Search
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search process name…")
        self._search.textChanged.connect(self._on_search)
        search_row.addWidget(self._search, stretch=1)

        refresh_btn = QPushButton("⟳")
        refresh_btn.setFixedWidth(36)
        refresh_btn.setToolTip("Refresh process list")
        refresh_btn.clicked.connect(self._populate)
        search_row.addWidget(refresh_btn)
        lay.addLayout(search_row)

        # Process list
        grp = QGroupBox("Running Processes")
        gv  = QVBoxLayout(grp)
        self._model = QStandardItemModel()
        self._model.setHorizontalHeaderLabels(["Process Name", "PID", "Path"])

        self._proxy = QSortFilterProxyModel()
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._proxy.setFilterKeyColumn(0)

        self._tree = QTreeView()
        self._tree.setModel(self._proxy)
        self._tree.setRootIsDecorated(False)
        self._tree.setSelectionMode(QTreeView.SelectionMode.SingleSelection)
        self._tree.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self._tree.setAlternatingRowColors(True)
        self._tree.setSortingEnabled(True)
        self._tree.header().setStretchLastSection(True)
        self._tree.doubleClicked.connect(self._on_double_click)
        self._tree.selectionModel().selectionChanged.connect(self._on_selection)
        gv.addWidget(self._tree)
        lay.addWidget(grp, stretch=1)

        # Selected label
        self._sel_lbl = QLabel("Nothing selected")
        self._sel_lbl.setObjectName("subtitle_label")
        lay.addWidget(self._sel_lbl)

        # Buttons
        btn_row = QHBoxLayout()
        browse_btn = QPushButton("📁  Browse .exe…")
        browse_btn.clicked.connect(self._browse_exe)
        btn_row.addWidget(browse_btn)
        btn_row.addStretch()

        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        self._ok_btn = box.button(QDialogButtonBox.StandardButton.Ok)
        self._ok_btn.setEnabled(False)
        box.accepted.connect(self._on_ok)
        box.rejected.connect(self.reject)
        btn_row.addWidget(box)
        lay.addLayout(btn_row)

    # ── Populate ───────────────────────────────────────────────────────────

    def _populate(self):
        self._model.removeRows(0, self._model.rowCount())
        seen: set[str] = set()
        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                name = proc.info["name"] or ""
                pid  = proc.info["pid"]
                exe  = proc.info["exe"] or ""
                if not name or name.lower() in seen:
                    continue
                seen.add(name.lower())
                # Gray out already-pinned ones
                row = [
                    QStandardItem(name),
                    QStandardItem(str(pid)),
                    QStandardItem(exe),
                ]
                if name.lower() in {p.lower() for p in self._already_pinned}:
                    for item in row:
                        item.setForeground(Qt.GlobalColor.darkGray)
                        item.setToolTip("Already pinned")
                self._model.appendRow(row)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        self._tree.setColumnWidth(0, 200)
        self._tree.setColumnWidth(1, 60)

    # ── Slots ──────────────────────────────────────────────────────────────

    def _on_search(self, text: str):
        self._proxy.setFilterFixedString(text)

    def _on_selection(self):
        indexes = self._tree.selectedIndexes()
        if not indexes:
            return
        row  = indexes[0].row()
        name = self._proxy.index(row, 0).data()
        path = self._proxy.index(row, 2).data()
        self._set_selection(name, path or "")

    def _on_double_click(self):
        self._on_ok()

    def _browse_exe(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Application", "C:\\Program Files",
            "Executables (*.exe);;All Files (*)"
        )
        if path:
            name = os.path.basename(path)
            self._set_selection(name, path)

    def _set_selection(self, name: str, path: str):
        self._selected_name = name
        self._selected_path = path
        self._sel_lbl.setText(f"Selected:  <b>{name}</b>  —  {path or '(no path)'}")
        self._ok_btn.setEnabled(bool(name))

    def _on_ok(self):
        if self._selected_name:
            self.accept()

    # ── Result ─────────────────────────────────────────────────────────────

    def result_process(self) -> Tuple[str, str]:
        """Returns (process_name, exe_path)."""
        return self._selected_name, self._selected_path
