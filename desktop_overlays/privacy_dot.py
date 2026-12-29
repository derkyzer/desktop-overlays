"""Always-on-top Mic / Camera active status indicator pill (Windows winreg)."""

from __future__ import annotations

import sys
from typing import Callable, Optional, Tuple

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import theme


def _is_capability_in_use(cap_name: str) -> bool:
    """Check Windows ConsentStore LastUsedTimeStop == 0 (read-only, zero media access)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        base = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\{cap_name}"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as root:
            idx = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, idx)
                    idx += 1
                except OSError:
                    break
                if sub == "NonPackaged":
                    with winreg.OpenKey(root, sub) as np_key:
                        j = 0
                        while True:
                            try:
                                app = winreg.EnumKey(np_key, j)
                                j += 1
                            except OSError:
                                break
                            if _key_active(np_key, app):
                                return True
                elif _key_active(root, sub):
                    return True
    except Exception:
        return False
    return False


def _key_active(parent_key, sub_name: str) -> bool:
    try:
        import winreg

        with winreg.OpenKey(parent_key, sub_name) as k:
            start, _ = winreg.QueryValueEx(k, "LastUsedTimeStart")
            stop, _ = winreg.QueryValueEx(k, "LastUsedTimeStop")
            return bool(start) and int(stop) == 0
    except Exception:
        return False


class PrivacyDotOverlay(QWidget):
    """Minimal pill showing live MIC / CAM active status without touching devices."""

    def __init__(
        self,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit
        self._mic_active = False
        self._cam_active = False
        self._dragging = False
        self._drag_offset = QPoint()

        self.setWindowTitle("Mic / Cam Status")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.resize(138, 32)
        self._place_default()

        self._timer = QTimer(self)
        self._timer.setInterval(1200)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        self._poll()

    def _place_default(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.x() + geo.width() - self.width() - 36, geo.y() + 14)

    def _poll(self) -> None:
        if not self.isVisible():
            return
        state: Tuple[bool, bool] = (
            _is_capability_in_use("microphone"),
            _is_capability_in_use("webcam"),
        )
        if state != (self._mic_active, self._cam_active):
            self._mic_active, self._cam_active = state
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            border = theme.MAGENTA if (self._mic_active or self._cam_active) else theme.BORDER
            painter.setPen(QPen(border, 1.0))
            painter.setBrush(theme.SURFACE)
            painter.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))

            font = QFont("JetBrains Mono", 9, QFont.Weight.Bold)
            font.setStyleHint(QFont.StyleHint.Monospace)
            painter.setFont(font)

            # MIC indicator
            mic_col = theme.MAGENTA if self._mic_active else QColor(100, 114, 130, 160)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(mic_col)
            painter.drawEllipse(QRectF(12, 11, 10, 10))
            painter.setPen(theme.TEXT if self._mic_active else theme.TEXT_MUTED)
            painter.drawText(QRectF(28, 0, 36, 32), Qt.AlignmentFlag.AlignVCenter, "MIC")

            # CAM indicator
            cam_col = theme.YELLOW if self._cam_active else QColor(100, 114, 130, 160)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(cam_col)
            painter.drawEllipse(QRectF(74, 11, 10, 10))
            painter.setPen(theme.TEXT if self._cam_active else theme.TEXT_MUTED)
            painter.drawText(QRectF(90, 0, 40, 32), Qt.AlignmentFlag.AlignVCenter, "CAM")
        finally:
            painter.end()

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)
        act_hide = QAction("Hide Mic / Cam Dot", menu)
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
