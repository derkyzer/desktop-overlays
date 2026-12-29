"""Translucent always-on-top Screen Ruler & Crosshair overlay (PySide6)."""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import theme


class RulerOverlay(QWidget):
    """Draggable pixel/mm/in ruler with rotation and crosshair toggle."""

    THICKNESS = 62
    RESIZE_MARGIN = 14

    def __init__(
        self,
        unit: str = "px",
        vertical: bool = False,
        length: int = 640,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._unit = unit if unit in ("px", "mm", "in") else "px"
        self._vertical = bool(vertical)
        self._length = max(240, min(1800, int(length)))
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit

        self._dragging = False
        self._resizing_edge: Optional[str] = None  # "start" | "end" | None
        self._drag_offset = QPoint()
        self._resize_anchor = QPoint()
        self._resize_start_len = self._length
        self._resize_start_pos = QPoint()

        self.setWindowTitle("Screen Ruler")
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self._apply_size()
        self._center_default()

    def _apply_size(self) -> None:
        if self._vertical:
            self.resize(self.THICKNESS, self._length)
        else:
            self.resize(self._length, self.THICKNESS)

    def _center_default(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(
            geo.x() + (geo.width() - self.width()) // 2,
            geo.y() + (geo.height() - self.height()) // 2,
        )

    def _px_per_unit(self) -> tuple[float, int]:
        screen = QApplication.primaryScreen()
        dpi = float(screen.logicalDotsPerInch()) if screen is not None else 96.0
        if self._unit == "in":
            return dpi, 10
        if self._unit == "mm":
            return dpi / 25.4, 5
        return 100.0, 10  # 100 px major tick, 10 px minor

    def set_unit(self, unit: str) -> None:
        if unit in ("px", "mm", "in"):
            self._unit = unit
            self.update()

    def toggle_orientation(self) -> None:
        center = self.geometry().center()
        self._vertical = not self._vertical
        self._apply_size()
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)
        self.update()

    def set_length(self, length: int) -> None:
        self._length = max(240, min(1800, int(length)))
        self._apply_size()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint_impl(painter)
        finally:
            painter.end()

    def _paint_impl(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()
        h = self.height()

        bg = QColor(theme.SURFACE.red(), theme.SURFACE.green(), theme.SURFACE.blue(), 220)
        painter.setPen(QPen(theme.CYAN, 1.0))
        painter.setBrush(bg)
        painter.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))

        font = QFont("JetBrains Mono", 8)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)

        major_px, subdivisions = self._px_per_unit()
        minor_px = major_px / subdivisions
        span = h if self._vertical else w
        unit_step = 100 if self._unit == "px" else 1

        max_ticks = int(span / max(minor_px, 1.0)) + 1
        for i in range(max_ticks):
            pos = i * minor_px
            if pos >= span:
                break
            is_major = (i % subdivisions == 0)
            is_mid = (subdivisions % 2 == 0 and i % (subdivisions // 2) == 0 and not is_major)
            tick_len = 22 if is_major else (14 if is_mid else 8)
            color = theme.CYAN if is_major else QColor(216, 225, 234, 150)
            painter.setPen(QPen(color, 1.0))

            if self._vertical:
                painter.drawLine(0, int(round(pos)), tick_len, int(round(pos)))
                painter.drawLine(w - 1, int(round(pos)), w - 1 - tick_len // 2, int(round(pos)))
                if is_major and pos + 14 < span:
                    val = (i // subdivisions) * unit_step
                    painter.setPen(theme.TEXT)
                    painter.drawText(QRectF(tick_len + 2, pos + 2, w - tick_len - 6, 14), Qt.AlignmentFlag.AlignLeft, str(val))
            else:
                painter.drawLine(int(round(pos)), 0, int(round(pos)), tick_len)
                painter.drawLine(int(round(pos)), h - 1, int(round(pos)), h - 1 - tick_len // 2)
                if is_major and pos + 30 < span:
                    val = (i // subdivisions) * unit_step
                    painter.setPen(theme.TEXT)
                    painter.drawText(QRectF(pos + 3, tick_len + 2, 48, 16), Qt.AlignmentFlag.AlignLeft, str(val))

        # Unit badge
        badge = f"{self._unit.upper()} · {self._length}px"
        painter.setPen(theme.TEXT_MUTED)
        if self._vertical:
            painter.drawText(QRectF(2, h - 20, w - 4, 16), Qt.AlignmentFlag.AlignCenter, self._unit.upper())
        else:
            painter.drawText(QRectF(w - 110, h - 22, 102, 16), Qt.AlignmentFlag.AlignRight, badge)

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)

        act_rot = QAction("Rotate (Horizontal / Vertical)", menu)
        act_rot.triggered.connect(self.toggle_orientation)
        menu.addAction(act_rot)

        menu.addSeparator()
        for u, label in (("px", "Units: Pixels (px)"), ("mm", "Units: Millimeters (mm)"), ("in", "Units: Inches (in)")):
            act = QAction(label, menu, checkable=True)
            act.setChecked(self._unit == u)
            act.triggered.connect(lambda _=False, unit=u: self.set_unit(unit))
            menu.addAction(act)

        menu.addSeparator()
        for ln in (400, 640, 960, 1280):
            act = QAction(f"Length: {ln}px", menu)
            act.triggered.connect(lambda _=False, L=ln: self.set_length(L))
            menu.addAction(act)

        menu.addSeparator()
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)
        act_hide = QAction("Hide Ruler", menu)
        act_hide.triggered.connect(self.hide)
        menu.addAction(act_hide)
        if self._on_quit:
            act_quit = QAction("Quit App", menu)
            act_quit.triggered.connect(self._on_quit)
            menu.addAction(act_quit)

        menu.exec(global_pos)

    def _hit_edge(self, pos) -> Optional[str]:
        if self._vertical:
            if pos.y() <= self.RESIZE_MARGIN:
                return "start"
            if pos.y() >= self.height() - self.RESIZE_MARGIN:
                return "end"
        else:
            if pos.x() <= self.RESIZE_MARGIN:
                return "start"
            if pos.x() >= self.width() - self.RESIZE_MARGIN:
                return "end"
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._hit_edge(event.position())
            if edge is not None:
                self._resizing_edge = edge
                self._resize_anchor = event.globalPosition().toPoint()
                self._resize_start_len = self._length
                self._resize_start_pos = self.pos()
                return
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._resizing_edge and (event.buttons() & Qt.MouseButton.LeftButton):
            cur = event.globalPosition().toPoint()
            delta = (cur.y() - self._resize_anchor.y()) if self._vertical else (cur.x() - self._resize_anchor.x())
            if self._resizing_edge == "end":
                new_len = max(180, min(2400, self._resize_start_len + delta))
                self._length = new_len
                self._apply_size()
            else:
                new_len = max(180, min(2400, self._resize_start_len - delta))
                applied = self._resize_start_len - new_len
                self._length = new_len
                self._apply_size()
                if self._vertical:
                    self.move(self._resize_start_pos.x(), self._resize_start_pos.y() + applied)
                else:
                    self.move(self._resize_start_pos.x() + applied, self._resize_start_pos.y())
            self.update()
            return

        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return

        edge = self._hit_edge(event.position())
        if edge is not None:
            self.setCursor(Qt.CursorShape.SizeVerCursor if self._vertical else Qt.CursorShape.SizeHorCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._dragging = False
        self._resizing_edge = None
