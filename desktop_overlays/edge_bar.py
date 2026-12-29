"""Ultra-thin always-on-top edge progress bar synced to CircularTimerOverlay."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from . import theme
from .timer_overlay import CircularTimerOverlay


class EdgeProgressBar(QWidget):
    """Click-through 4px screen-top progress strip driven by the timer."""

    BAR_HEIGHT = 4

    def __init__(self, timer_overlay: CircularTimerOverlay) -> None:
        super().__init__()
        self._timer_overlay = timer_overlay
        self.setWindowTitle("Edge Progress Bar")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.Tool
        )
        self._reposition()

        self._tick = QTimer(self)
        self._tick.setInterval(80)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start()

    def _reposition(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.geometry()
        self.setGeometry(geo.x(), geo.y(), geo.width(), self.BAR_HEIGHT)

    def _on_tick(self) -> None:
        if self.isVisible():
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            w = self.width()
            h = self.height()
            painter.fillRect(0, 0, w, h, QColor(12, 16, 22, 175))
            ratio = self._timer_overlay.progress_ratio
            color = self._timer_overlay.accent_color
            fill_w = max(0, int(round(w * ratio)))
            if fill_w > 0:
                painter.fillRect(0, 0, fill_w, h, color)
        finally:
            painter.end()
