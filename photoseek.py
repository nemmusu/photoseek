#!/usr/bin/env python3
"""
PhotoSeek - find photos by describing them in plain words.

Looks through folders and zip archives with a vision AI model that runs entirely
on your computer (llama.cpp): your photos never leave it.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QKeySequence, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog,
    QDialogButtonBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListView, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QProgressBar, QPushButton, QRadioButton, QSlider, QSpinBox, QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import components
import engine

APP = engine.APP_NAME
ITEM_ROLE = Qt.UserRole + 1
TERMS_ROLE = Qt.UserRole + 2     # numbers (from 1) of the search terms a photo shows

STYLE = """
* { font-family: 'Segoe UI'; font-size: 10pt; }
QMainWindow, QDialog { background: #16181d; }
QWidget#side { background: #1c1f26; border-right: 1px solid #2a2e38; }
QLabel { color: #d7dae0; }
QLabel#title { font-size: 18pt; font-weight: 600; color: #ffffff; }
QLabel#dlgtitle { font-size: 14pt; font-weight: 600; color: #ffffff; }
QLabel#subtitle, QLabel#hint { color: #8b92a1; }
QLabel#step { color: #ffffff; font-size: 10.5pt; font-weight: 600; }
QLabel#count { font-size: 12pt; font-weight: 600; color: #ffffff; }
QLabel#empty { color: #5d6472; font-size: 12pt; }
QLabel#ok { color: #5fd08a; font-weight: 600; }
QLabel#todo { color: #e0b35a; font-weight: 600; }
QLineEdit, QComboBox, QSpinBox {
    background: #12141a; color: #e6e8ec; border: 1px solid #2f3440;
    border-radius: 6px; padding: 7px 9px; selection-background-color: #3b6fd9;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: #4f8cff; }
QLineEdit:disabled { color: #5d6472; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1c1f26; color: #e6e8ec; selection-background-color: #3b6fd9; }
QListWidget, QTableWidget {
    background: #12141a; color: #d7dae0; border: 1px solid #2a2e38; border-radius: 8px; outline: 0;
}
QListWidget#sources::item { padding: 5px 6px; border-radius: 4px; }
QListWidget#sources::item:selected { background: #2b3550; color: #ffffff; }
QListWidget#grid { border: none; background: #16181d; }
QListWidget#grid::item { color: #aab0bd; border-radius: 8px; padding: 4px; margin: 3px; }
QListWidget#grid::item:hover { background: #1f232c; }
QListWidget#grid::item:selected { background: #2b4480; color: #ffffff; }
QListWidget#cats { border: none; background: transparent; }
QListWidget#cats::item { color: #c4c8d0; background: #1f232c; border: 1px solid #2f3440;
    border-radius: 12px; padding: 3px 11px; margin: 2px 3px; }
QListWidget#cats::item:hover { background: #2a2f3b; }
QListWidget#cats::item:selected { background: #3b6fd9; border-color: #3b6fd9; color: #ffffff; }
QTableWidget { gridline-color: #23262f; }
QTableWidget::item { padding: 4px 8px; }
QTableWidget::item:selected { background: #2b3550; color: #ffffff; }
QHeaderView::section { background: #1c1f26; color: #8b92a1; border: none; padding: 7px 8px; font-weight: 600; }
QPushButton {
    background: #262a34; color: #e6e8ec; border: 1px solid #343a47;
    border-radius: 6px; padding: 7px 13px;
}
QPushButton:hover { background: #2f3441; }
QPushButton:pressed { background: #22262f; }
QPushButton:disabled { color: #5d6472; background: #1f222a; border-color: #2a2e38; }
QPushButton#primary { background: #3b6fd9; border-color: #3b6fd9; color: white; font-weight: 600; padding: 9px 16px; }
QPushButton#primary:hover { background: #4f8cff; }
QPushButton#primary:disabled { background: #283a63; border-color: #283a63; color: #7f8aa3; }
QPushButton#danger:hover { background: #5a2a2e; border-color: #7a363b; }
QPushButton#link { background: transparent; border: none; color: #7da7ff; padding: 4px 0; text-align: left; }
QPushButton#link:hover { color: #a9c5ff; }
QCheckBox, QRadioButton { color: #c4c8d0; spacing: 8px; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #4a5162; border-radius: 4px; background: #12141a; }
QCheckBox::indicator:hover { border-color: #4f8cff; }
QCheckBox::indicator:checked { background: #4f8cff; border: 3px solid #1c1f26; outline: 1px solid #4f8cff; }
QCheckBox::indicator:disabled { border-color: #2f3440; }
QRadioButton::indicator { width: 14px; height: 14px; border: 1px solid #4a5162; border-radius: 8px; background: #12141a; }
QRadioButton::indicator:hover { border-color: #4f8cff; }
QRadioButton::indicator:checked { border: 1px solid #4f8cff; border-radius: 8px; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 #4f8cff, stop:0.42 #4f8cff, stop:0.5 #12141a, stop:1 #12141a); }
QProgressBar { background: #12141a; border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background: #4f8cff; border-radius: 4px; }
QSlider::groove:horizontal { height: 4px; background: #2f3440; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; border-radius: 7px; background: #4f8cff; }
QScrollBar:vertical { background: transparent; width: 11px; margin: 0; }
QScrollBar::handle:vertical { background: #343a47; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #465066; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { height: 0; background: none; }
QMenu { background: #1c1f26; color: #e6e8ec; border: 1px solid #343a47; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 4px; }
QMenu::item:selected { background: #3b6fd9; }
QToolTip { background: #262a34; color: #e6e8ec; border: 1px solid #343a47; padding: 4px; }
QFrame#line { background: #2a2e38; border: none; }
QFrame#card { background: #1c1f26; border: 1px solid #2a2e38; border-radius: 8px; }
"""


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    return lab


def hline() -> QFrame:
    f = QFrame()
    f.setObjectName("line")
    f.setFrameShape(QFrame.NoFrame)
    f.setFixedHeight(1)
    return f


def open_path(path) -> None:
    """Open a file or folder with the system's default application."""
    path = str(path)
    if engine.WINDOWS:
        os.startfile(path)
        return
    # a frozen build must not pass its own bundled libraries on to the file manager
    try:
        subprocess.Popen(["xdg-open", path], env=engine.child_env(), stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def fmt_time(sec: float) -> str:
    sec = int(sec)
    if sec < 60:
        return "less than a minute"
    if sec < 3600:
        return f"about {sec // 60} min"
    return f"about {sec // 3600} h {sec % 3600 // 60} min"


def fmt_size(n: float) -> str:
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB"


# ----------------------------- Worker threads -----------------------------
class SearchThread(QThread):
    status = Signal(str)
    scanned = Signal(int)                         # number of images found
    result = Signal(object, object, object, str, bool)
    failed = Signal(str)

    def __init__(self, cfg, server, query, sources, restart):
        super().__init__()
        self.cfg, self.server, self.query = cfg, server, query
        self.sources, self.restart = list(sources), restart
        self.stop_ev = threading.Event()
        self.pause_ev = threading.Event()
        self.state = None

    def run(self):
        try:
            cfg = self.cfg
            prompt = engine.build_prompt(self.query, cfg.broad)
            self.state = engine.State(prompt, cfg)
            if self.restart:
                self.state.reset()
            self.status.emit("Looking for photos…")
            last = [0.0]

            def prog(n):
                if time.time() - last[0] > 0.2:
                    last[0] = time.time()
                    self.status.emit(f"Looking for photos… {n:,} so far")

            items = engine.scan(self.sources, cfg.recursive, cfg.in_zips, self.stop_ev, prog)
            if self.stop_ev.is_set():
                return
            self.scanned.emit(len(items))
            if not items:
                return
            if any(self.state.get(it.key) is None for it in items):
                self.server.ensure(cfg, self.stop_ev, self.status.emit)
                if self.stop_ev.is_set():
                    return
            self.status.emit("Searching…")
            engine.run_search(cfg, self.server, prompt, items, self.state, self.result.emit,
                              self.stop_ev, self.pause_ev, len(engine.split_terms(self.query)))
        except Exception as e:  # shown to the user
            self.failed.emit(str(e))


class CopyThread(QThread):
    progress = Signal(int)
    done = Signal(int, str)

    def __init__(self, jobs, dest):
        super().__init__()
        self.jobs, self.dest = jobs, Path(dest)   # jobs: [(item, new_stem or None)]

    def run(self):
        cache, ok, err = {}, 0, ""
        try:
            for i, (it, stem) in enumerate(self.jobs, 1):
                try:
                    engine.copy_item(it, self.dest, cache, stem)
                    ok += 1
                except Exception as e:
                    err = f"{it.name}: {e}"
                self.progress.emit(i)
        finally:
            for zf in cache.values():
                zf.close()
        self.done.emit(ok, err)


class SetupThread(QThread):
    progress = Signal(str, object, object)   # label, done bytes, total bytes
    status = Signal(str)
    done = Signal(str)                       # "" = ok, "cancelled", or an error message

    def __init__(self, cfg, backend):
        super().__init__()
        self.cfg, self.backend = cfg, backend
        self.cancel = threading.Event()

    def run(self):
        try:
            components.install_missing(self.cfg, self.backend, self.progress.emit,
                                       self.cancel, self.status.emit)
            self.done.emit("")
        except components.Cancelled:
            self.done.emit("cancelled")
        except Exception as e:
            self.done.emit(str(e) or type(e).__name__)


# ----------------------------- Dialogs -----------------------------
class SetupDialog(QDialog):
    """First-run setup: downloads the AI engine and the vision model."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.worker: SetupThread | None = None
        self.t_last, self.b_last, self.speed = 0.0, 0, 0.0
        self.setWindowTitle(f"Set up {APP}")
        self.setMinimumWidth(560)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(26, 24, 26, 20)
        lay.setSpacing(12)
        lay.addWidget(label("One-time setup", "dlgtitle"))
        lay.addWidget(label(
            f"{APP} works entirely on this computer, so your photos stay private. "
            "It needs to download its AI components once; after that it also works offline.", "subtitle", True))

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 12, 16, 12)
        cl.setSpacing(8)
        self.rows = {}
        for key, name in (("engine", "AI engine"), ("model", "Vision model")):
            row = QHBoxLayout()
            name_lab = label(name)
            name_lab.setMinimumHeight(24)
            row.addWidget(name_lab)
            row.addStretch(1)
            st = QLabel()
            row.addWidget(st)
            cl.addLayout(row)
            self.rows[key] = st
        lay.addWidget(card)

        self.hw_row = QWidget()
        hr = QHBoxLayout(self.hw_row)
        hr.setContentsMargins(0, 0, 0, 0)
        hr.addWidget(label("Optimised for"))
        self.backend = QComboBox()
        rec = components.recommended_backend()
        for key, text in components.BACKEND_LABEL.items():
            self.backend.addItem(text + ("  ·  recommended" if key == rec else ""), key)
        self.backend.setCurrentIndex(self.backend.findData(rec))
        self.backend.currentIndexChanged.connect(self._refresh)
        hr.addWidget(self.backend, 1)
        lay.addWidget(self.hw_row)
        self.hw = label(f"Detected: {components.hardware_summary()}", "hint")
        lay.addWidget(self.hw)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        lay.addWidget(self.bar)
        self.info = label("", "hint", True)
        self.info.setMinimumHeight(36)
        self.info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.info)

        row = QHBoxLayout()
        self.b_existing = QPushButton("I already have these files…")
        self.b_existing.setObjectName("link")
        self.b_existing.setCursor(Qt.PointingHandCursor)
        self.b_existing.clicked.connect(self._use_existing)
        row.addWidget(self.b_existing)
        row.addStretch(1)
        self.b_close = QPushButton("Not now")
        self.b_close.clicked.connect(self.reject)
        self.b_go = QPushButton("Download and install")
        self.b_go.setObjectName("primary")
        self.b_go.setDefault(True)
        self.b_go.clicked.connect(self._go)
        row.addWidget(self.b_close)
        row.addWidget(self.b_go)
        lay.addLayout(row)
        self._refresh()

    def _refresh(self):
        m = components.all_missing(self.cfg)
        backend = self.backend.currentData()
        need = 0
        sizes = components.sizes_mb(self.cfg, backend)
        for key, miss in (("engine", m["engine"]), ("model", m["model"] or m["mmproj"])):
            st = self.rows[key]
            if miss:
                mb = sizes[key]
                need += mb
                st.setText(f"To download · about {fmt_size(mb * 1e6)}")
                st.setObjectName("todo")
            else:
                st.setText("✓  Installed")
                st.setObjectName("ok")
            st.style().unpolish(st)
            st.style().polish(st)
        ready = not any(m.values())
        busy = self.worker is not None
        self.hw_row.setVisible(m["engine"])
        self.hw.setVisible(m["engine"])
        self.backend.setEnabled(not busy)
        self.b_existing.setVisible(not self.cfg.ready() and not busy)
        self.b_go.setVisible(not ready)
        self.b_go.setEnabled(not busy)
        self.bar.setVisible(busy)
        if not busy:
            self.b_close.setText("Done" if ready else "Not now")
            if ready:
                self.info.setText("Everything is installed. You are ready to search.")
            else:
                self.info.setText(f"About {fmt_size(need * 1e6)} will be downloaded. "
                                  "You can cancel and continue later: the download resumes where it stopped.")

    def _go(self):
        self.worker = SetupThread(self.cfg, self.backend.currentData())
        self.worker.progress.connect(self._progress)
        self.worker.status.connect(self._status)
        self.worker.done.connect(self._done)
        self.bar.setRange(0, 0)
        self.b_close.setText("Cancel")
        self.t_last, self.b_last, self.speed = time.time(), 0, 0.0
        self._refresh()
        self.info.setText("Starting…")
        self.worker.start()

    def _status(self, text: str):
        self.bar.setRange(0, 0)
        self.info.setText(text)

    def _progress(self, name, done, total):
        now = time.time()
        if done < self.b_last:
            self.b_last = done
        if now - self.t_last >= 1.0:
            inst = (done - self.b_last) / (now - self.t_last)
            self.speed = inst if not self.speed else 0.6 * self.speed + 0.4 * inst
            self.t_last, self.b_last = now, done
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
            txt = f"{name} · {fmt_size(done)} of {fmt_size(total)}"
            if self.speed > 0:
                txt += f" · {self.speed / 1e6:.1f} MB/s · {fmt_time((total - done) / self.speed)} left"
        else:
            txt = f"{name} · {fmt_size(done)}"
        self.info.setText(txt)

    def _done(self, msg: str):
        self.worker.wait()
        self.worker = None
        self._refresh()
        if msg == "cancelled":
            self.info.setText("Download paused. Press “Download and install” to continue.")
        elif msg:
            self.info.setText("The download did not complete.")
            QMessageBox.warning(self, APP, msg)
        else:
            self.b_close.setObjectName("primary")
            self.b_close.style().unpolish(self.b_close)
            self.b_close.style().polish(self.b_close)

    def _use_existing(self):
        if SettingsDialog(self.cfg, self, advanced_open=True).exec():
            engine.save_settings(self.cfg)
            self._refresh()

    def reject(self):
        if self.worker:
            self.worker.cancel.set()
            self.info.setText("Cancelling…")
            return
        if self.cfg.ready():
            super().accept()
        else:
            super().reject()

    def closeEvent(self, e):
        if self.worker:          # a download is running: cancel it first
            self.reject()
            e.ignore()
        else:
            e.accept()


class PathEdit(QWidget):
    def __init__(self, value: str, filt: str):
        super().__init__()
        self.filt = filt
        self.edit = QLineEdit(value)
        btn = QPushButton("Browse…")
        btn.clicked.connect(self.browse)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.edit, 1)
        lay.addWidget(btn)

    def browse(self):
        start = str(Path(self.edit.text()).parent) if self.edit.text() else ""
        f, _ = QFileDialog.getOpenFileName(self, "Choose the file", start, self.filt)
        if f:
            self.edit.setText(os.path.normpath(f))

    def text(self) -> str:
        return self.edit.text().strip()


class SettingsDialog(QDialog):
    DETAIL = [("Fast", 512), ("Balanced (recommended)", 768), ("Detailed", 1024), ("Very detailed (slow)", 1536)]

    def __init__(self, cfg, parent=None, advanced_open=False):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Settings")
        self.setMinimumWidth(640)

        self.detail = QComboBox()
        for text, v in self.DETAIL:
            self.detail.addItem(text, v)
        if self.detail.findData(cfg.max_side) < 0:
            self.detail.addItem(f"Custom ({cfg.max_side} px)", cfg.max_side)
        self.detail.setCurrentIndex(self.detail.findData(cfg.max_side))
        self.parallel = QSpinBox()
        self.parallel.setRange(0, 32)
        self.parallel.setSpecialValueText("Automatic")
        self.parallel.setValue(cfg.parallel)

        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.addRow("Image detail", self.detail)
        form.addRow("Photos analysed at once", self.parallel)
        note = label("More detail finds small things better but is slower. Changing it makes past searches "
                     "start again. Analysing more photos at once is faster but needs more graphics memory.",
                     "hint", True)

        self.server = PathEdit(cfg.llama_server, f"llama-server (llama-server{engine.EXE});;All files (*)")
        self.model = PathEdit(cfg.model, "GGUF models (*.gguf);;All files (*)")
        self.mmproj = PathEdit(cfg.mmproj, "GGUF models (*.gguf);;All files (*)")
        self.adv = QWidget()
        af = QFormLayout(self.adv)
        af.setContentsMargins(0, 0, 0, 0)
        af.setVerticalSpacing(10)
        af.addRow("AI engine (llama-server)", self.server)
        af.addRow("Vision model", self.model)
        af.addRow("Vision model, image part (mmproj)", self.mmproj)
        self.b_adv = QPushButton()
        self.b_adv.setObjectName("link")
        self.b_adv.setCursor(Qt.PointingHandCursor)
        self.b_adv.clicked.connect(lambda: self._toggle_adv(not self.adv.isVisible()))

        row = QHBoxLayout()
        b_data = QPushButton("Open data folder")
        b_data.clicked.connect(lambda: (engine.DATA_DIR.mkdir(parents=True, exist_ok=True),
                                        open_path(engine.DATA_DIR)))
        b_about = QPushButton("About")
        b_about.clicked.connect(self._about)
        b_comp = QPushButton("AI components…")
        b_comp.setVisible(not advanced_open)
        b_comp.clicked.connect(lambda: SetupDialog(self.cfg, self).exec())
        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        row.addWidget(b_comp)
        row.addWidget(b_data)
        row.addWidget(b_about)
        row.addStretch(1)
        row.addWidget(box)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 16)
        lay.setSpacing(12)
        lay.addLayout(form)
        lay.addWidget(note)
        lay.addWidget(hline())
        lay.addWidget(self.b_adv)
        lay.addWidget(self.adv)
        lay.addStretch(1)
        lay.addLayout(row)
        self._toggle_adv(advanced_open)

    def _toggle_adv(self, show: bool):
        self.adv.setVisible(show)
        self.b_adv.setText(("▾" if show else "▸") + "  Advanced: use my own AI engine and model files")
        self.adjustSize()

    def _about(self):
        QMessageBox.about(self, f"About {APP}",
                          f"<b>{APP} {engine.__version__}</b><br><br>"
                          "Find photos by describing them in plain words.<br>"
                          "Everything runs on this computer: your photos are never uploaded.<br><br>"
                          "Built with llama.cpp, the LFM3-VL vision model by Liquid AI, Qt for Python and Pillow.")

    def accept(self):
        c = self.cfg
        c.llama_server, c.model, c.mmproj = self.server.text(), self.model.text(), self.mmproj.text()
        c.fill_defaults()
        c.parallel, c.max_side = self.parallel.value(), self.detail.currentData()
        super().accept()


class ExportDialog(QDialog):
    """Where to save the chosen photos and how to name the copies."""

    def __init__(self, entries, dest: str, parent=None):
        super().__init__(parent)
        self.entries = entries                     # [(item, QIcon)]
        n = len(entries)
        self.setWindowTitle("Save photos")
        self.setMinimumWidth(620)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(10)
        lay.addWidget(label(f"Save {n} photo{'s' if n != 1 else ''}", "dlgtitle"))
        lay.addWidget(label("Copies are made: your original photos are never moved or changed.", "subtitle", True))
        lay.addSpacing(4)

        lay.addWidget(label("Save in", "step"))
        row = QHBoxLayout()
        self.dest = QLineEdit(dest)
        b = QPushButton("Choose folder…")
        b.clicked.connect(self._browse)
        row.addWidget(self.dest, 1)
        row.addWidget(b)
        lay.addLayout(row)
        lay.addSpacing(6)

        lay.addWidget(label("File names", "step"))
        self.r_keep = QRadioButton("Keep the original names")
        self.r_affix = QRadioButton("Add text before or after each name")
        self.r_each = QRadioButton("Rename the photos one by one")
        self.group = QButtonGroup(self)
        for r in (self.r_keep, self.r_affix, self.r_each):
            self.group.addButton(r)
        self.r_keep.setChecked(True)
        lay.addWidget(self.r_keep)
        lay.addWidget(self.r_affix)

        self.affix = QWidget()
        ar = QHBoxLayout(self.affix)
        ar.setContentsMargins(26, 0, 0, 0)
        self.prefix = QLineEdit()
        self.prefix.setPlaceholderText("Text before, e.g. Holiday_")
        self.suffix = QLineEdit()
        self.suffix.setPlaceholderText("Text after, e.g. _2024")
        ar.addWidget(self.prefix)
        ar.addWidget(label("name", "hint"))
        ar.addWidget(self.suffix)
        lay.addWidget(self.affix)
        lay.addWidget(self.r_each)

        self.table = QTableWidget(n, 2)
        self.table.setHorizontalHeaderLabels(["Photo", "New name"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(54)
        self.table.setIconSize(QSize(46, 46))
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.AllEditTriggers)
        self.table.setMinimumHeight(250)
        for i, (item, icon) in enumerate(entries):
            orig = QTableWidgetItem(icon, item.name)
            orig.setFlags(Qt.ItemIsEnabled)
            orig.setToolTip(item.display)
            self.table.setItem(i, 0, orig)
            self.table.setItem(i, 1, QTableWidgetItem(Path(item.name).stem))
        lay.addWidget(self.table)
        self.each_hint = label("Click a name to change it. The file type (.jpg, .png…) is kept automatically.", "hint")
        lay.addWidget(self.each_hint)

        self.preview = label("", "hint", True)
        lay.addWidget(self.preview)
        lay.addSpacing(4)

        box = QDialogButtonBox()
        self.b_ok = box.addButton(f"Save {n} photo{'s' if n != 1 else ''}", QDialogButtonBox.AcceptRole)
        self.b_ok.setObjectName("primary")
        box.addButton("Cancel", QDialogButtonBox.RejectRole)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

        self.group.buttonClicked.connect(self._mode)
        self.prefix.textChanged.connect(self._update_preview)
        self.suffix.textChanged.connect(self._update_preview)
        self.dest.textChanged.connect(self._update_preview)
        self._mode()

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Choose where to save the photos",
                                             self.dest.text() or str(Path.home()))
        if d:
            self.dest.setText(os.path.normpath(d))

    def _mode(self, *_):
        self.affix.setVisible(self.r_affix.isChecked())
        self.table.setVisible(self.r_each.isChecked())
        self.each_hint.setVisible(self.r_each.isChecked())
        self.preview.setVisible(not self.r_each.isChecked())
        if self.r_affix.isChecked():
            self.prefix.setFocus()
        self._update_preview()
        self.adjustSize()

    def _stem(self, row: int):
        item = self.entries[row][0]
        orig = Path(item.name).stem
        if self.r_affix.isChecked():
            return f"{self.prefix.text()}{orig}{self.suffix.text()}"
        if self.r_each.isChecked():
            return self.table.item(row, 1).text().strip() or orig
        return None

    def _update_preview(self):
        item = self.entries[0][0]
        stem = self._stem(0)
        new = (engine.clean_name(stem) or Path(item.name).stem) + Path(item.name).suffix if stem else item.name
        self.preview.setText(f"Example:  {item.name}  →  {new}" if new != item.name
                             else f"Example:  {item.name}  (unchanged)")
        self.b_ok.setEnabled(bool(self.dest.text().strip()))

    def result_jobs(self):
        return [(item, self._stem(i)) for i, (item, _) in enumerate(self.entries)]

    def dest_dir(self) -> str:
        return os.path.normpath(self.dest.text().strip())

    def accept(self):
        self.table.setCurrentItem(None)  # commit a name still being edited
        try:
            Path(self.dest_dir()).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, APP, f"This folder cannot be used:\n{self.dest_dir()}\n\n{e}")
            return
        super().accept()


# ----------------------------- Widgets -----------------------------
class SourceList(QListWidget):
    """List of places to search: accepts folders, zips and images dropped from Explorer."""
    dropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setObjectName("sources")
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setTextElideMode(Qt.ElideMiddle)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hint = QLabel("Drop folders or zip files here,\nor use the buttons below", self)
        self.hint.setObjectName("empty")
        self.hint.setStyleSheet("font-size: 9.5pt;")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.model().rowsInserted.connect(self._sync)
        self.model().rowsRemoved.connect(self._sync)

    def _sync(self, *_):
        self.hint.setVisible(self.count() == 0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.hint.setGeometry(self.rect())

    def dragEnterEvent(self, e):
        e.acceptProposedAction() if e.mimeData().hasUrls() else e.ignore()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.dropped.emit(paths)
            e.acceptProposedAction()


class ChipList(QListWidget):
    """Compact row of clickable labels that wraps, and scrolls when there are very many."""
    MAX_ROWS = 3

    def __init__(self):
        super().__init__()
        self.setObjectName("cats")
        self.setFlow(QListView.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setSelectionMode(QAbstractItemView.MultiSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)

    def fit(self):
        """As tall as its rows, up to MAX_ROWS (then it scrolls)."""
        if not self.count():
            return
        self.doItemsLayout()
        row = self.visualItemRect(self.item(0)).height() or 30
        shown = [self.item(i) for i in range(self.count()) if not self.item(i).isHidden()]
        bottom = max(self.visualItemRect(it).bottom() for it in shown) + self.verticalScrollBar().value()
        h = min(bottom + 3, row * self.MAX_ROWS + 2)
        if h != self.height():
            self.setFixedHeight(h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.size().width() != e.oldSize().width():
            QTimer.singleShot(0, self.fit)


# ----------------------------- Main window -----------------------------
class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = engine.load_settings()
        self.server = engine.Server()
        self.worker: SearchThread | None = None
        self.copy_thread: CopyThread | None = None
        self.total = self.done = self.errors = self.new_done = 0
        self.t_start = 0.0
        self.last_error = ""
        self.last_state = None
        self.failed = ""            # why the last search could not run
        self.pending = []           # results waiting to be drawn (in batches)
        self.search_terms = []      # the separate things the current search asks for
        self.cat_counts = []        # photos found for each of them
        self.cat_filter = set()     # term numbers to show; empty = all
        self.n_visible = 0

        self.setWindowTitle(APP)
        self.resize(1280, 820)
        self.setMinimumSize(1000, 660)
        self._build()
        self._load_ui()
        self._set_mode("idle")

        self.flush_timer = QTimer(self, interval=120, timeout=self._flush)
        self.flush_timer.start()

    # ---------- construction ----------
    def _build(self):
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(380)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(20, 20, 20, 16)
        sl.setSpacing(9)

        sl.addWidget(label(APP, "title"))
        sl.addWidget(label("Find photos by describing them.\nEverything stays on your computer.", "subtitle"))
        sl.addSpacing(12)

        sl.addWidget(label("1 ·  What are you looking for?", "step"))
        self.query = QComboBox()
        self.query.setEditable(True)
        self.query.setInsertPolicy(QComboBox.NoInsert)
        self.query.lineEdit().setPlaceholderText("one or more things in English, separated by commas")
        self.query.lineEdit().returnPressed.connect(self.start)
        self.query.setToolTip("Describe it in your own words. English is recommended: the AI model is\n"
                              "small and efficient, and English is what it understands best.\n\n"
                              "Several things at once: separate them with commas.\n"
                              "    dogs, cats, horses   →   photos showing any of them\n\n"
                              "Specific photos: describe them in more detail.\n"
                              "    red car at night   →   only photos that fit the whole description")
        sl.addWidget(self.query)
        self.terms = label("", "hint", True)
        self.terms.setMinimumHeight(34)
        self.terms.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        sl.addWidget(self.terms)
        self.query.editTextChanged.connect(self._show_terms)
        self._show_terms(self.query.currentText())
        self.broad = QCheckBox("Also include details and related things")
        self.broad.setToolTip("On: also finds parts, details and related subjects (more results).\n"
                              "Off: only when the subject is clearly visible (fewer wrong results).")
        sl.addWidget(self.broad)
        sl.addSpacing(12)

        sl.addWidget(label("2 ·  Where should I look?", "step"))
        self.sources = SourceList()
        self.sources.dropped.connect(self.add_sources)
        sl.addWidget(self.sources, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        b_dir = QPushButton("Add folder…")
        b_zip = QPushButton("Add zip or photos…")
        self.b_rm = QPushButton("Remove")
        b_dir.clicked.connect(self.pick_dir)
        b_zip.clicked.connect(self.pick_files)
        self.b_rm.clicked.connect(self.remove_sources)
        for b in (b_dir, b_zip, self.b_rm):
            row.addWidget(b)
        sl.addLayout(row)
        self.recursive = QCheckBox("Include sub-folders")
        self.in_zips = QCheckBox("Look inside zip files too")
        sl.addWidget(self.recursive)
        sl.addWidget(self.in_zips)
        sl.addSpacing(12)

        sl.addWidget(label("3 ·  Search", "step"))
        self.b_start = QPushButton("Start search")
        self.b_start.setObjectName("primary")
        self.b_start.clicked.connect(self.start)
        sl.addWidget(self.b_start)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.b_pause = QPushButton("Pause")
        self.b_stop = QPushButton("Stop")
        self.b_stop.setObjectName("danger")
        self.b_pause.clicked.connect(self.toggle_pause)
        self.b_stop.clicked.connect(self.stop)
        row.addWidget(self.b_pause)
        row.addWidget(self.b_stop)
        sl.addLayout(row)
        self.restart = QCheckBox("Start this search over from scratch")
        self.restart.setToolTip("Normally a search you already ran continues where it stopped\n"
                                "and does not analyse again the photos it has already seen.")
        sl.addWidget(self.restart)
        sl.addSpacing(4)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        sl.addWidget(self.bar)
        self.status = label("Ready.", wrap=True)
        self.status.setMinimumHeight(54)
        self.status.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        sl.addWidget(self.status)

        self.b_settings = QPushButton("Settings…")
        self.b_settings.clicked.connect(self.open_settings)
        sl.addWidget(self.b_settings)

        # ---- right: results ----
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(18, 14, 18, 14)
        rl.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.count = label("No results yet", "count")
        top.addWidget(self.count)
        top.addStretch(1)
        top.addWidget(label("Size", "hint"))
        self.zoom = QSlider(Qt.Horizontal)
        self.zoom.setRange(96, engine.THUMB_SIDE)
        self.zoom.setFixedWidth(110)
        self.zoom.valueChanged.connect(self._apply_zoom)
        top.addWidget(self.zoom)
        top.addSpacing(10)
        self.b_all = QPushButton("Select all")
        self.b_discard = QPushButton("Remove wrong ones")
        self.b_discard.setToolTip("Removes the selected photos from the results (Delete key).\n"
                                  "Your files are not deleted.")
        self.b_copy = QPushButton("Save photos…")
        self.b_copy.setObjectName("primary")
        self.b_copy.setToolTip("Copy the selected photos (or all the photos shown, if none is selected) to a folder")
        self.b_all.clicked.connect(self.select_all)
        self.b_discard.clicked.connect(self.discard_selected)
        self.b_copy.clicked.connect(self.copy_selected)
        for b in (self.b_all, self.b_discard, self.b_copy):
            top.addWidget(b)
        rl.addLayout(top)

        self.cats = ChipList()
        self.cats.setToolTip("Click a category to see only its photos. You can pick more than one.")
        self.cats.itemSelectionChanged.connect(self._cats_changed)
        self.cats.hide()
        rl.addWidget(self.cats)

        self.grid = QListWidget()
        self.grid.setObjectName("grid")
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.grid.setUniformItemSizes(True)
        self.grid.setSpacing(6)
        self.grid.setTextElideMode(Qt.ElideMiddle)
        self.grid.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.grid.verticalScrollBar().setSingleStep(28)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._menu)
        self.grid.itemDoubleClicked.connect(lambda it: self.open_item(it.data(ITEM_ROLE)))
        self.grid.itemSelectionChanged.connect(self._update_count)

        self.empty = label("", "empty")
        self.empty.setAlignment(Qt.AlignCenter)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.grid)
        rl.addWidget(self.stack, 1)
        self._set_empty("Your matching photos will appear here.\n\n"
                        "Describe what you are looking for, add a folder and press “Start search”.")

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(side)
        lay.addWidget(right, 1)
        self.setCentralWidget(central)

        delete = QAction(self)
        delete.setShortcut(QKeySequence.Delete)
        delete.triggered.connect(self.discard_selected)
        self.addAction(delete)

    def _set_empty(self, text: str):
        self.empty.setText(text)
        self.stack.setCurrentWidget(self.empty)

    def _load_ui(self):
        c = self.cfg
        self.query.addItems(c.history)
        self.query.setCurrentText(c.history[0] if c.history else "")
        self.query.lineEdit().setCursorPosition(0)
        for s in c.sources:
            self._add_source_row(s)
        self.recursive.setChecked(c.recursive)
        self.in_zips.setChecked(c.in_zips)
        self.broad.setChecked(c.broad)
        self.zoom.setValue(c.thumb_size)
        self._apply_zoom(c.thumb_size)

    def _save_ui(self):
        c = self.cfg
        c.sources = [self.sources.item(i).data(Qt.UserRole) for i in range(self.sources.count())]
        c.recursive, c.in_zips, c.broad = (self.recursive.isChecked(), self.in_zips.isChecked(),
                                           self.broad.isChecked())
        c.thumb_size = self.zoom.value()
        engine.save_settings(c)

    def first_run(self):
        if not self.cfg.ready():
            SetupDialog(self.cfg, self).exec()
            self._save_ui()

    # ---------- places ----------
    def _add_source_row(self, path: str):
        path = os.path.normpath(path)
        for i in range(self.sources.count()):
            if self.sources.item(i).data(Qt.UserRole).lower() == path.lower():
                return
        p = Path(path)
        kind = "📁" if p.is_dir() else ("🗜" if p.suffix.lower() == ".zip" else "🖼")
        it = QListWidgetItem(f"{kind}  {path}")
        it.setData(Qt.UserRole, path)
        it.setToolTip(path)
        if not p.exists():
            it.setForeground(QColor("#c9706f"))
            it.setToolTip(path + "\n(not found)")
        self.sources.addItem(it)

    def add_sources(self, paths):
        for p in paths:
            pp = Path(p)
            if pp.is_dir() or pp.suffix.lower() == ".zip" or pp.suffix.lower() in engine.IMG_EXT:
                self._add_source_row(p)
        self._save_ui()

    def _start_dir(self) -> str:
        pics = Path.home() / "Pictures"
        return str(pics if pics.is_dir() else Path.home())

    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Choose a folder to search", self._start_dir())
        if d:
            self.add_sources([d])

    def pick_files(self):
        exts = " ".join("*" + e for e in sorted(engine.IMG_EXT))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Choose zip files or photos", self._start_dir(),
            f"Zip files and photos (*.zip {exts});;All files (*)")
        if files:
            self.add_sources(files)

    def remove_sources(self):
        for it in self.sources.selectedItems() or ([self.sources.item(0)] if self.sources.count() == 1 else []):
            self.sources.takeItem(self.sources.row(it))
        self._save_ui()

    # ---------- search ----------
    def _set_mode(self, mode: str):
        self.mode = mode
        running = mode in ("running", "paused")
        self.b_start.setEnabled(not running)
        self.b_pause.setEnabled(running)
        self.b_stop.setEnabled(running)
        self.b_pause.setText("Resume" if mode == "paused" else "Pause")
        for w in (self.query, self.sources, self.b_rm, self.recursive, self.in_zips,
                  self.broad, self.restart, self.b_settings):
            w.setEnabled(not running)

    def _show_terms(self, text: str):
        """Says how the text will be understood, as it is typed."""
        terms = engine.split_terms(text)
        if len(terms) > 1:
            shown = "  ·  ".join(terms[:6]) + (f"  ·  +{len(terms) - 6} more" if len(terms) > 6 else "")
            self.terms.setText(f"Finds photos showing any of these {len(terms)}:  {shown}")
        else:
            self.terms.setText("Use commas to look for several things at once (dogs, cats, horses), "
                               "or add detail for specific photos (red car at night).")

    def start(self):
        if self.mode != "idle":
            return
        query = self.query.currentText().strip()
        sources = [self.sources.item(i).data(Qt.UserRole) for i in range(self.sources.count())]
        if not query:
            self.status.setText("First describe what you are looking for (step 1).")
            self.query.setFocus()
            return
        if not sources:
            self.status.setText("Add at least one folder or zip file to search (step 2).")
            return
        if not any(Path(s).exists() for s in sources):
            self.status.setText("None of the places in the list can be found.")
            return
        if not self.cfg.ready():
            if not SetupDialog(self.cfg, self).exec() or not self.cfg.ready():
                self.status.setText("The AI components are needed before searching.")
                return

        hist = [query] + [h for h in self.cfg.history if h.lower() != query.lower()]
        self.cfg.history = hist[:25]
        self.query.blockSignals(True)
        self.query.clear()
        self.query.addItems(self.cfg.history)
        self.query.setCurrentIndex(0)
        self.query.blockSignals(False)
        self._save_ui()

        self.grid.clear()
        self.pending.clear()
        self._setup_cats(engine.split_terms(query))
        self._set_empty("Searching…\n\nMatching photos appear here as they are found.")
        self.total = self.done = self.errors = self.new_done = 0
        self.t_start = 0.0
        self.last_error = ""
        self.failed = ""
        self.bar.setRange(0, 0)  # busy until the total is known
        self._update_count()

        t = SearchThread(self.cfg, self.server, query, sources, self.restart.isChecked())
        t.status.connect(self.status.setText)
        t.scanned.connect(self._on_scanned)
        t.result.connect(self._on_result)
        t.failed.connect(self._on_failed)
        t.finished.connect(self._on_finished)
        self.worker = t
        self.restart.setChecked(False)
        self._set_mode("running")
        t.start()

    def toggle_pause(self):
        if not self.worker:
            return
        if self.mode == "running":
            self.worker.pause_ev.set()
            self._set_mode("paused")
        elif self.mode == "paused":
            self.worker.pause_ev.clear()
            self.t_start = 0.0  # measure the speed again from now
            self.new_done = 0
            self._set_mode("running")
        self._update_status()

    def stop(self):
        if self.worker:
            self.worker.stop_ev.set()
            self.b_stop.setEnabled(False)
            self.b_pause.setEnabled(False)
            self.status.setText("Stopping…")

    def _on_scanned(self, n: int):
        self.total = n
        self.bar.setRange(0, max(n, 1))
        self.bar.setValue(0)

    def _on_result(self, item, match, thumb, err, cached):
        # queued from the worker threads: collected here, drawn in batches by _flush
        self.pending.append((item, match, thumb, err, cached))

    def _flush(self):
        if not self.pending:
            return
        batch, self.pending = self.pending, []
        self.grid.setUpdatesEnabled(False)
        for item, match, thumb, err, cached in batch:
            self.done += 1
            if not cached:
                if not self.t_start:
                    self.t_start = time.time()
                self.new_done += 1
            if match is None:
                self.errors += 1
                self.last_error = f"{item.name}: {err}"
            elif match and thumb:
                self._add_thumb(item, thumb, match)
        self.grid.setUpdatesEnabled(True)
        self._update_cats()
        if self.grid.count():
            self.stack.setCurrentWidget(self.grid)
        if self.bar.maximum() != max(self.total, 1):
            self.bar.setRange(0, max(self.total, 1))
        self.bar.setValue(self.done)
        self._update_count()
        if self.mode != "idle":
            self._update_status()

    # ---------- categories (one per search term) ----------
    def _setup_cats(self, terms):
        self.search_terms = terms if len(terms) > 1 else []
        self.cat_counts = [0] * len(self.search_terms)
        self.cat_filter = set()
        self.n_visible = 0
        self.cats.blockSignals(True)
        self.cats.clear()
        if self.search_terms:
            self.cats.addItem("All")
            self.cats.addItems(self.search_terms)
            self.cats.item(0).setSelected(True)
        self.cats.blockSignals(False)
        self.cats.setVisible(bool(self.search_terms))
        self._update_cats(force=True)

    def _update_cats(self, force=False):
        if not self.search_terms:
            return
        texts = [f"All   {self.grid.count():,}"] + [f"{t}   {n:,}" for t, n in zip(self.search_terms, self.cat_counts)]
        changed = force
        for i, text in enumerate(texts):
            chip = self.cats.item(i)
            if chip.text() != text:
                chip.setText(text)
                changed = True
            # a category shows up only once it has photos
            empty = i > 0 and not self.cat_counts[i - 1] and not chip.isSelected()
            if chip.isHidden() != empty:
                chip.setHidden(empty)
                changed = True
        if changed:
            self.cats.fit()

    def _cats_changed(self):
        chosen = {self.cats.row(it) for it in self.cats.selectedItems()}
        if 0 in chosen and self.cat_filter and len(chosen) > 1:
            chosen = {0}                     # "All" clicked while a filter was on
        elif len(chosen) > 1:
            chosen.discard(0)                # a category clicked while "All" was on
        if not chosen:
            chosen = {0}
        self.cats.blockSignals(True)
        for i in range(self.cats.count()):
            self.cats.item(i).setSelected(i in chosen)
        self.cats.blockSignals(False)
        self.cat_filter = set() if chosen == {0} else chosen
        self._apply_filter()

    def _shown(self, terms) -> bool:
        return not self.cat_filter or bool(self.cat_filter & terms)

    def _apply_filter(self):
        self.grid.setUpdatesEnabled(False)
        self.grid.blockSignals(True)
        self.grid.clearSelection()
        self.n_visible = 0
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            show = self._shown(it.data(TERMS_ROLE))
            it.setHidden(not show)
            self.n_visible += show
        self.grid.blockSignals(False)
        self.grid.setUpdatesEnabled(True)
        self.grid.scrollToTop()
        self._update_count()

    def _visible_items(self):
        its = [self.grid.item(i) for i in range(self.grid.count())]
        return [it for it in its if not it.isHidden()] if self.cat_filter else its

    def select_all(self):
        if not self.cat_filter:
            self.grid.selectAll()
            return
        self.grid.blockSignals(True)
        for it in self._visible_items():
            it.setSelected(True)
        self.grid.blockSignals(False)
        self._update_count()

    def _add_thumb(self, item, thumb: bytes, match=True):
        img = QPixmap()
        if not img.loadFromData(thumb, "JPG"):
            return
        # centred in a square, so landscape and portrait photos line up with their names below
        side = max(img.width(), img.height(), 1)
        pm = QPixmap(side, side)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.drawPixmap((side - img.width()) // 2, (side - img.height()) // 2, img)
        p.end()
        icon = QIcon()
        icon.addPixmap(pm, QIcon.Normal)
        icon.addPixmap(pm, QIcon.Selected)  # no blue tint over a selected photo
        it = QListWidgetItem(icon, item.name)
        it.setData(ITEM_ROLE, item)
        terms = frozenset(n for n in match if n <= len(self.search_terms)) if isinstance(match, list) else frozenset()
        it.setData(TERMS_ROLE, terms)
        for n in terms:
            self.cat_counts[n - 1] += 1
        names = ", ".join(self.search_terms[n - 1] for n in sorted(terms))
        it.setToolTip(item.display + (f"\nShows: {names}" if names else ""))
        it.setTextAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.grid.addItem(it)
        if self._shown(terms):
            self.n_visible += 1
        else:
            it.setHidden(True)

    def _update_status(self):
        if self.mode == "idle" or not self.total:
            return
        head = f"{self.done:,} of {self.total:,} photos checked"
        if self.errors:
            head += f" · {self.errors} skipped"
        line2 = ""
        if self.mode == "paused":
            line2 = "Paused."
        elif self.t_start and self.new_done >= 8:
            rate = self.new_done / max(time.time() - self.t_start, 0.001)
            left = (self.total - self.done) / rate if rate else 0
            line2 = f"{rate:.1f} photos per second · {fmt_time(left)} left"
        self.status.setText(head + ("\n" + line2 if line2 else ""))

    def _update_count(self):
        n, sel = self.grid.count(), len(self.grid.selectedItems())
        if n == 0:
            self.count.setText("No results yet" if self.mode != "idle" or not self.total else "No results")
        else:
            txt = f"{n:,} photos found" if n != 1 else "1 photo found"
            if self.cat_filter:
                txt = f"{self.n_visible:,} of {n:,} photos shown"
            self.count.setText(txt + (f"  ·  {sel} selected" if sel else ""))
        shown = self.n_visible if self.cat_filter else n
        self.b_all.setEnabled(shown > 0)
        self.b_copy.setEnabled(shown > 0 and self.copy_thread is None)
        self.b_copy.setText(f"Save {sel} selected…" if sel else "Save photos…")
        self.b_discard.setEnabled(sel > 0)

    def _on_failed(self, msg: str):
        self.failed = msg
        if "--selftest" not in sys.argv:
            QMessageBox.warning(self, APP, msg)

    def _on_finished(self):
        t, self.worker = self.worker, None
        if t and t.state:
            self.last_state = t.state
        QApplication.processEvents()  # deliver the last queued results
        self._flush()
        stopped = bool(t and t.stop_ev.is_set())
        self._set_mode("idle")
        self.bar.setRange(0, max(self.total, 1))
        self.bar.setValue(self.done if self.total else 0)
        n = self.grid.count()
        if self.failed:
            self.status.setText("The search could not run: " + self.failed.split("\n")[0])
        elif self.total:
            msg = (f"Search stopped: {self.done:,} of {self.total:,} photos checked, {n:,} found.\n"
                   "Start it again to continue from here." if stopped else
                   f"Search complete: {self.total:,} photos checked, {n:,} found.")
            if self.errors:
                msg += f"\n{self.errors} could not be read (last: {self.last_error[:110]})"
            self.status.setText(msg)
        elif not stopped and t and not t.isRunning():
            self.status.setText("No photos were found in the places you chose.")
        else:
            self.status.setText("Ready.")
        if n == 0:
            self._set_empty("No photo matches your description.\n\nTry describing it differently, or tick "
                            "“Also include details and related things”."
                            if self.total and not stopped and self.done >= self.total
                            else "Your matching photos will appear here.")
        self._update_count()

    # ---------- actions on results ----------
    def _menu(self, pos):
        it = self.grid.itemAt(pos)
        if not it:
            return
        item = it.data(ITEM_ROLE)
        m = QMenu(self)
        m.addAction("Open", lambda: self.open_item(item))
        m.addAction("Show in folder", lambda: self.reveal(item))
        m.addSeparator()
        m.addAction("Save a copy…", self.copy_selected)
        m.addAction("Remove from results", self.discard_selected)
        m.exec(self.grid.viewport().mapToGlobal(pos))

    def open_item(self, item):
        try:
            open_path(engine.extract_to_temp(item))
        except Exception as e:
            self.status.setText(f"Could not open {item.name}: {e}")

    def reveal(self, item):
        if engine.WINDOWS:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(item.source)])
        else:  # file managers cannot all select a file: open its folder
            open_path(Path(item.source).parent)

    def discard_selected(self):
        sel = self.grid.selectedItems()
        if not sel:
            return
        state = self.worker.state if self.worker else self.last_state
        for it in sel:
            if state:
                state.set(it.data(ITEM_ROLE).key, False)
            for n in it.data(TERMS_ROLE) or ():
                self.cat_counts[n - 1] -= 1
            self.n_visible -= 1
            self.grid.takeItem(self.grid.row(it))
        if state:
            state.save()
        self._update_cats()
        self._update_count()

    def copy_selected(self):
        its = self.grid.selectedItems() or self._visible_items()
        if not its or self.copy_thread:
            return
        its.sort(key=self.grid.row)
        dlg = ExportDialog([(it.data(ITEM_ROLE), it.icon()) for it in its], self.cfg.dest_dir, self)
        if dlg.exec():
            self.start_copy(dlg.result_jobs(), dlg.dest_dir())

    def start_copy(self, jobs, dest):
        self.cfg.dest_dir = os.path.normpath(dest)
        self._save_ui()
        n = len(jobs)
        t = CopyThread(jobs, dest)
        t.progress.connect(lambda i: self.status.setText(f"Saving photos… {i} of {n}")
                           if self.mode == "idle" else None)
        t.done.connect(self._copy_done)
        self.copy_thread = t
        self._update_count()
        t.start()

    def _copy_done(self, ok: int, err: str):
        dest = self.cfg.dest_dir
        self.copy_thread.wait()
        self.copy_thread = None
        self._update_count()
        msg = f"{ok} photo{'s' if ok != 1 else ''} saved in\n{dest}"
        if err:
            msg += f"\n\nSome photos could not be saved (last: {err[:120]})"
        if self.mode == "idle":
            self.status.setText(msg)
        box = QMessageBox(QMessageBox.Information, APP, msg, parent=self)
        open_btn = box.addButton("Open folder", QMessageBox.ActionRole)
        box.addButton("Close", QMessageBox.AcceptRole)
        box.exec()
        if box.clickedButton() is open_btn:
            open_path(dest)

    # ---------- misc ----------
    def _apply_zoom(self, s: int):
        self.grid.setIconSize(QSize(s, s))
        self.grid.setGridSize(QSize(s + 30, s + 48))

    def open_settings(self):
        if SettingsDialog(self.cfg, self).exec():
            self._save_ui()
            if not self.cfg.ready():
                SetupDialog(self.cfg, self).exec()

    def closeEvent(self, e):
        self._save_ui()
        if self.worker:
            self.worker.stop_ev.set()
            self.worker.wait(20000)
        if self.copy_thread:
            self.copy_thread.wait(60000)
        self.server.stop()
        engine.clear_temp()
        e.accept()


def make_app() -> QApplication:
    app = QApplication(sys.argv)
    app.setApplicationName(APP)
    app.setApplicationVersion(engine.__version__)
    app.setDesktopFileName("photoseek")   # Linux: matches photoseek.desktop (taskbar icon)
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#16181d"))
    pal.setColor(QPalette.WindowText, QColor("#d7dae0"))
    pal.setColor(QPalette.Base, QColor("#12141a"))
    pal.setColor(QPalette.Text, QColor("#e6e8ec"))
    pal.setColor(QPalette.Button, QColor("#262a34"))
    pal.setColor(QPalette.ButtonText, QColor("#e6e8ec"))
    pal.setColor(QPalette.Highlight, QColor("#3b6fd9"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.PlaceholderText, QColor("#5d6472"))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)
    icon = engine.RES_DIR / ("icon.ico" if engine.WINDOWS else "icon.png")
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    return app


def _write_log(text: str) -> None:
    try:
        engine.DATA_DIR.mkdir(parents=True, exist_ok=True)
        with engine.APP_LOG.open("a", encoding="utf-8") as f:
            f.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n{text}\n")
    except OSError:
        pass


def log_error(what: str, exc: BaseException) -> None:
    _write_log(what + "\n" + "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


def _excepthook(etype, value, tb):
    text = "".join(traceback.format_exception(etype, value, tb))
    _write_log(text)
    if QApplication.instance():
        QMessageBox.critical(None, APP, f"Something went wrong:\n\n{value}\n\nDetails were saved in\n{engine.APP_LOG}")


def _selftest(app, win, args) -> None:
    """PhotoSeek.exe --selftest <folder> <description>: runs one search without showing the
    window and writes selftest.json / selftest.png in the data folder (used to check a build)."""
    import json
    out = {"version": engine.__version__, "frozen": engine.FROZEN, "ready": win.cfg.ready()}
    try:
        win.resize(1280, 820)
        win.sources.clear()
        win.add_sources([args[0]])
        win.query.setCurrentText(args[1])
        win.start()
        while win.mode != "idle":
            app.processEvents()
            time.sleep(0.01)
        out.update(total=win.total, checked=win.done, found=win.grid.count(), errors=win.errors,
                   failed=win.failed,
                   status=win.status.text(), last_error=win.last_error,
                   categories=dict(zip(win.search_terms, win.cat_counts)))
        win.grab().save(str(engine.DATA_DIR / "selftest.png"))
    except Exception as e:
        out["exception"] = f"{type(e).__name__}: {e}"
    win.close()
    (engine.DATA_DIR / "selftest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


def _install_components(args) -> None:
    """photoseek --install-components [cuda|vulkan|cpu]: downloads the AI components without
    the window (for terminals, servers and testing). Without a choice, the recommended one."""
    cfg = engine.load_settings()
    backend = args[0] if args and args[0] in components.BACKEND_LABEL else components.recommended_backend()
    print(f"{APP} {engine.__version__}: {components.hardware_summary()}; engine build: {backend}", flush=True)
    last = [0.0, ""]

    def progress(name, done, total):
        if time.time() - last[0] > 2 or done == total:
            last[0] = time.time()
            print(f"  {name}: {fmt_size(done)}" + (f" of {fmt_size(total)}" if total else ""), flush=True)

    try:
        components.install_missing(cfg, backend, progress, threading.Event(), lambda s: print(s, flush=True))
    except Exception as e:
        print(f"Failed: {e}", file=sys.stderr)
        sys.exit(1)
    print("Ready." if cfg.ready() else "Something is still missing.", flush=True)
    sys.exit(0 if cfg.ready() else 1)


def main() -> None:
    if engine.WINDOWS:  # own taskbar icon instead of the Python one
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PhotoSeek.App")
            # lets the installer and the uninstaller see that PhotoSeek is open (AppMutex)
            main.mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "PhotoSeekAppMutex")
        except Exception:
            pass
    if "--install-components" in sys.argv:
        _install_components(sys.argv[sys.argv.index("--install-components") + 1:])
        return
    sys.excepthook = _excepthook
    app = make_app()
    win = Main()
    if "--selftest" in sys.argv:
        _selftest(app, win, sys.argv[sys.argv.index("--selftest") + 1:])
        return
    win.show()
    QTimer.singleShot(150, win.first_run)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
