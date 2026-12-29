"""Always-on-top magnified Color Picker / Eyedropper Loupe (PySide6 / Qt 6)."""

from __future__ import annotations

import colorsys
import time
from typing import Callable, Optional

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QCursor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import theme


class ColorPickerOverlay(QWidget):
    """Floating screen loupe that samples pixels and copies HEX/RGB/HSL."""

    def __init__(
        self,
        zoom: int = 10,
        copy_format: str = "hex",
        on_open_settings: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._zoom = max(4, min(20, int(zoom)))
        self._copy_format = copy_format if copy_format in ("hex", "rgb", "hsl") else "hex"
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit

        self._sample_color = QColor(0, 255, 255)
        self._sample_pos = QPoint(0, 0)
        self._snapshot = None
        self._copied_until = 0.0
        self._copied_text = ""
        self._dragging = False
        self._drag_offset = QPoint()

        self.setWindowTitle("Color Picker Loupe")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.resize(196, 232)
        self._place_default()

        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._sample_under_cursor)
        self._timer.start()

    def _place_default(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(geo.x() + 36, geo.y() + 48)

    def _format_color(self, c: QColor, fmt: str) -> str:
        if fmt == "rgb":
            return f"rgb({c.red()}, {c.green()}, {c.blue()})"
        if fmt == "hsl":
            h, l, s = colorsys.rgb_to_hls(c.red() / 255.0, c.green() / 255.0, c.blue() / 255.0)
            return f"hsl({int(round(h * 360))}, {int(round(s * 100))}%, {int(round(l * 100))}%)"
        return c.name(QColor.NameFormat.HexRgb).upper()

    def _sample_under_cursor(self) -> None:
        if not self.isVisible():
            return
        cp = QCursor.pos()
        self._sample_pos = cp
        screen = QApplication.screenAt(cp) or QApplication.primaryScreen()
        if screen is None:
            return
        half = max(5, 88 // self._zoom)
        size = half * 2 + 1
        try:
            geo = screen.geometry()
            lx = cp.x() - geo.x() - half
            ly = cp.y() - geo.y() - half
            pix = screen.grabWindow(0, lx, ly, size, size)
            img = pix.toImage()
            if not img.isNull() and img.width() > half and img.height() > half:
                self._snapshot = pix
                self._sample_color = img.pixelColor(half, half)
        except Exception:
            pass
        self.update()

    def copy_current(self, fmt: Optional[str] = None) -> str:
        chosen = fmt or self._copy_format
        txt = self._format_color(self._sample_color, chosen)
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(txt)
        self._copied_text = f"COPIED {txt}"
        self._copied_until = time.monotonic() + 1.1
        self.update()
        return txt

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint_impl(painter)
        finally:
            painter.end()

    def _paint_impl(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w = self.width()
        h = self.height()

        painter.setPen(QPen(theme.CYAN, 1.0))
        painter.setBrush(theme.SURFACE)
        painter.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))

        view = QRectF(8, 8, w - 16, w - 16)
        if self._snapshot is not None:
            painter.drawPixmap(view.toRect(), self._snapshot)
        else:
            painter.fillRect(view, theme.BG)

        # Center pixel reticle
        cx = view.center().x()
        cy = view.center().y()
        cell = max(6.0, float(self._zoom))
        painter.setPen(QPen(theme.CYAN, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(cx - cell / 2.0, cy - cell / 2.0, cell, cell))

        # Swatch + readout
        sw_y = view.bottom() + 8
        painter.setBrush(self._sample_color)
        painter.setPen(QPen(theme.BORDER, 1.0))
        painter.drawRect(QRectF(8, sw_y, 26, 26))

        font = QFont("JetBrains Mono", 9, QFont.Weight.Bold)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)

        if time.monotonic() < self._copied_until:
            painter.setPen(theme.CYAN)
            painter.drawText(QRectF(40, sw_y, w - 48, 26), Qt.AlignmentFlag.AlignVCenter, self._copied_text)
        else:
            painter.setPen(theme.TEXT)
            painter.drawText(
                QRectF(40, sw_y, w - 48, 14),
                Qt.AlignmentFlag.AlignVCenter,
                self._format_color(self._sample_color, self._copy_format),
            )
            painter.setPen(theme.TEXT_MUTED)
            painter.drawText(
                QRectF(40, sw_y + 14, w - 48, 12),
                Qt.AlignmentFlag.AlignVCenter,
                f"({self._sample_pos.x()}, {self._sample_pos.y()})",
            )

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)

        act_copy = QAction(f"Copy {self._copy_format.upper()}", menu)
        act_copy.triggered.connect(lambda: self.copy_current())
        menu.addAction(act_copy)

        menu.addSeparator()
        for fmt in ("hex", "rgb", "hsl"):
            act = QAction(f"Format: {fmt.upper()}", menu, checkable=True)
            act.setChecked(self._copy_format == fmt)
            act.triggered.connect(lambda _=False, f=fmt: setattr(self, "_copy_format", f))
            menu.addAction(act)

        menu.addSeparator()
        for z in (6, 10, 14):
            act = QAction(f"Zoom: {z}×", menu, checkable=True)
            act.setChecked(self._zoom == z)
            act.triggered.connect(lambda _=False, val=z: setattr(self, "_zoom", val))
            menu.addAction(act)

        menu.addSeparator()
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)
        act_hide = QAction("Hide Color Picker", menu)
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

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.copy_current()
