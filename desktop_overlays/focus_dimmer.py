"""Click-through active-window Focus Dimmer / Spotlight overlay (PySide6)."""

from __future__ import annotations

import ctypes
import sys
from typing import Optional

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication, QWidget


def _get_active_window_rect(screen) -> Optional[QRect]:
    if sys.platform != "win32":
        return None
    try:
        class _RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        rect = _RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
        # Convert physical Win32 pixels -> Qt device-independent logical pixels
        dpr = float(screen.devicePixelRatio()) if screen is not None else 1.0
        if dpr <= 0:
            dpr = 1.0
        left = int(round(rect.left / dpr))
        top = int(round(rect.top / dpr))
        right = int(round(rect.right / dpr))
        bottom = int(round(rect.bottom / dpr))
        w = right - left
        h = bottom - top
        if w <= 10 or h <= 10:
            return None
        return QRect(left, top, w, h)
    except Exception:
        return None


class FocusDimmerOverlay(QWidget):
    """Dims everything outside the active foreground window (click-through)."""

    def __init__(self, opacity: float = 0.48) -> None:
        super().__init__()
        self._dim_opacity = max(0.1, min(0.85, float(opacity)))
        self._cutout: Optional[QRect] = None

        self.setWindowTitle("Focus Dimmer")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.Tool
        )
        self._cover_screen()

        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._refresh_cutout)
        self._timer.start()

    def _cover_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())

    def set_dim_opacity(self, opacity: float) -> None:
        self._dim_opacity = max(0.1, min(0.85, float(opacity)))
        self.update()

    def _refresh_cutout(self) -> None:
        if not self.isVisible():
            return
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        rect = _get_active_window_rect(screen)
        if rect is not None:
            local = QRect(
                rect.x() - self.x(),
                rect.y() - self.y(),
                rect.width(),
                rect.height(),
            )
            self._cutout = local
        else:
            self._cutout = None
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            path = QPainterPath()
            path.addRect(0, 0, self.width(), self.height())
            if self._cutout is not None:
                hole = QPainterPath()
                hole.addRect(self._cutout)
                path = path.subtracted(hole)
            dim = QColor(4, 6, 10, int(round(self._dim_opacity * 255)))
            painter.fillPath(path, dim)
        finally:
            painter.end()
