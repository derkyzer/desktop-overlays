"""Minimal translucent always-on-top Quick Pin Note overlay (PySide6)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import theme


def _note_path() -> Path:
    return Path.home() / ".config" / "desktop-overlays" / "quick_note.txt"


class QuickNoteOverlay(QWidget):
    """Local-only floating sticky note saved outside the git repository."""

    def __init__(
        self,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit
        self._dragging = False
        self._drag_offset = QPoint()

        self.setWindowTitle("Quick Pin Note")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setWindowOpacity(0.92)
        self.resize(260, 190)
        self.setStyleSheet(
            """
            QWidget#noteRoot {
                background-color: #0c1016;
                border: 1px solid #00ffff;
            }
            QWidget#noteHeader {
                background-color: #11161f;
                border-bottom: 1px solid rgba(255, 255, 255, 0.14);
            }
            QLabel#noteTitle {
                color: #00ffff;
                font-family: "JetBrains Mono", Consolas, monospace;
                font-size: 10px;
                font-weight: bold;
                letter-spacing: 1px;
            }
            QPushButton#hdrBtn {
                background: transparent;
                color: #8b9bad;
                border: none;
                font-family: "JetBrains Mono", Consolas, monospace;
                font-size: 11px;
                padding: 2px 6px;
            }
            QPushButton#hdrBtn:hover {
                color: #00ffff;
            }
            QPlainTextEdit {
                background-color: #07090d;
                color: #d8e1ea;
                border: none;
                padding: 8px;
                font-family: "JetBrains Mono", Consolas, monospace;
                font-size: 11px;
            }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        shell = QWidget(self)
        shell.setObjectName("noteRoot")
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        header = QWidget(shell)
        header.setObjectName("noteHeader")
        hdr_layout = QHBoxLayout(header)
        hdr_layout.setContentsMargins(8, 4, 4, 4)
        title = QLabel("PIN NOTE", header)
        title.setObjectName("noteTitle")
        hdr_layout.addWidget(title)
        hdr_layout.addStretch(1)

        btn_hide = QPushButton("×", header)
        btn_hide.setObjectName("hdrBtn")
        btn_hide.clicked.connect(self.hide)
        hdr_layout.addWidget(btn_hide)
        shell_layout.addWidget(header)

        self.editor = QPlainTextEdit(shell)
        self.editor.setPlaceholderText("Quick local note (auto-saved outside git)…")
        self.editor.textChanged.connect(self._save_note)
        shell_layout.addWidget(self.editor)

        root.addWidget(shell)

        self._load_note()
        self._place_default()

    def _place_default(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.x() + geo.width() - self.width() - 36, geo.y() + 310)

    def _load_note(self) -> None:
        path = _note_path()
        if path.is_file():
            try:
                self.editor.blockSignals(True)
                self.editor.setPlainText(path.read_text(encoding="utf-8"))
            except Exception:
                pass
            finally:
                self.editor.blockSignals(False)

    def _save_note(self) -> None:
        try:
            path = _note_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(self.editor.toPlainText(), encoding="utf-8")
        except Exception:
            pass

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)

        act_clear = QAction("Clear Note", menu)
        act_clear.triggered.connect(lambda: self.editor.setPlainText(""))
        menu.addAction(act_clear)

        menu.addSeparator()
        for op in (0.95, 0.82, 0.65):
            act = QAction(f"Opacity: {int(op * 100)}%", menu)
            act.triggered.connect(lambda _=False, val=op: self.setWindowOpacity(val))
            menu.addAction(act)

        menu.addSeparator()
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)
        act_hide = QAction("Hide Note", menu)
        act_hide.triggered.connect(self.hide)
        menu.addAction(act_hide)
        if self._on_quit:
            act_quit = QAction("Quit App", menu)
            act_quit.triggered.connect(self._on_quit)
            menu.addAction(act_quit)
        menu.exec(global_pos)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._dragging = False
