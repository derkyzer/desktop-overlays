"""Click-through full-screen H/V alignment Crosshair overlay (PySide6)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from . import theme


class CrosshairOverlay(QWidget):
    """Translucent click-through alignment guides following the cursor."""

    def __init__(self, show_coords: bool = True, opacity: float = 0.7) -> None:
        super().__init__()
        self._show_coords = bool(show_coords)
        self._opacity = max(0.15, min(1.0, float(opacity)))
        self._cursor_local = QPoint(-1, -1)
        self._cursor_global = QPoint(0, 0)

        self.setWindowTitle("Alignment Crosshair")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.Tool
        )
        self._cover_screen()

        self._timer = QTimer(self)
        self._timer.setInterval(20)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _cover_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is not None:
            self.setGeometry(screen.geometry())

    def set_opacity(self, opacity: float) -> None:
        self._opacity = max(0.15, min(1.0, float(opacity)))
        self.update()

    def set_show_coords(self, enabled: bool) -> None:
        self._show_coords = bool(enabled)
        self.update()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        cp = QCursor.pos()
        if cp != self._cursor_global:
            self._cursor_global = cp
            self._cursor_local = self.mapFromGlobal(cp)
            self.update()

    def paintEvent(self, _event) -> None:
        if self._cursor_local.x() < 0 or self._cursor_local.y() < 0:
            return
        painter = QPainter(self)
        try:
            x = self._cursor_local.x()
            y = self._cursor_local.y()
            alpha = int(round(self._opacity * 255))
            pen = QPen(QColor(theme.CYAN.red(), theme.CYAN.green(), theme.CYAN.blue(), alpha), 1.0)
            pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(0, y, self.width(), y)
            painter.drawLine(x, 0, x, self.height())

            if self._show_coords:
                label = f"{self._cursor_global.x()}, {self._cursor_global.y()}"
                font = QFont("JetBrains Mono", 9, QFont.Weight.Bold)
                font.setStyleHint(QFont.StyleHint.Monospace)
                painter.setFont(font)
                bx = x + 12 if x + 110 < self.width() else x - 96
                by = y + 12 if y + 36 < self.height() else y - 28
                rect = QRectF(bx, by, 84, 22)
                painter.setPen(QPen(theme.CYAN, 1.0))
                painter.setBrush(QColor(theme.SURFACE.red(), theme.SURFACE.green(), theme.SURFACE.blue(), 220))
                painter.drawRect(rect)
                painter.setPen(theme.TEXT)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
        finally:
            painter.end()
