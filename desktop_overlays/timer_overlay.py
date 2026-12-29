"""Circular always-on-top countdown timer overlay (PySide6 / Qt 6)."""

from __future__ import annotations

import math
import time
from typing import Optional

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import theme


class CircularTimerOverlay(QWidget):
    """Frameless, translucent circular focus timer with progress arc."""

    MIN_SECONDS = 60
    MAX_SECONDS = 90 * 60

    def __init__(
        self,
        size: int = 240,
        initial_minutes: int = 25,
        autostart: bool = False,
        label: str = "FOCUS",
    ) -> None:
        super().__init__()
        self._full_size = max(140, min(520, int(size)))
        self._compact_size = max(92, self._full_size // 2)
        self._current_size = float(self._full_size)
        self._expanded = True

        self._initial_seconds = max(
            self.MIN_SECONDS, min(self.MAX_SECONDS, int(initial_minutes) * 60)
        )
        self._remaining = float(self._initial_seconds)
        self._running = bool(autostart)
        self._finished = False
        self._click_through = False
        self._bg_opacity = 0.72
        self._label = (label or "FOCUS").strip().upper()[:18]
        self._last_tick = time.monotonic()
        self._on_open_settings = None
        self._on_quit = None

        self._dragging = False
        self._drag_offset = QPoint()

        self._btn_start_rect = QRectF()
        self._btn_reset_rect = QRectF()
        self._btn_minus_rect = QRectF()
        self._btn_plus_rect = QRectF()

        self.setWindowTitle("Circular Timer")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.resize(self._full_size, self._full_size)
        self._center_on_screen()

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 fps smooth arc & pulse
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        self.move(
            geo.x() + geo.width() - self.width() - 36,
            geo.y() + 48,
        )

    def set_minutes(self, minutes: int, autostart: bool = False) -> None:
        clamped = max(self.MIN_SECONDS, min(self.MAX_SECONDS, int(minutes) * 60))
        self._initial_seconds = clamped
        self._remaining = float(clamped)
        self._finished = False
        self._running = bool(autostart)
        self._last_tick = time.monotonic()
        self.update()

    def set_label(self, label: str) -> None:
        self._label = (label or "FOCUS").strip().upper()[:18]
        self.update()

    def toggle_running(self) -> None:
        if self._finished:
            self.reset()
            return
        self._running = not self._running
        self._last_tick = time.monotonic()
        self.update()

    def reset(self) -> None:
        self._running = False
        self._finished = False
        self._remaining = float(self._initial_seconds)
        self._last_tick = time.monotonic()
        self.update()

    def toggle_expanded(self) -> None:
        self._expanded = not self._expanded
        self.update()

    def set_click_through(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._click_through:
            return
        self._click_through = enabled
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        if was_visible:
            self.show()

    @property
    def click_through(self) -> bool:
        return self._click_through

    @property
    def progress_ratio(self) -> float:
        if self._initial_seconds <= 0:
            return 0.0
        return max(0.0, min(1.0, self._remaining / self._initial_seconds))

    @property
    def accent_color(self) -> QColor:
        if self._finished:
            return QColor(theme.ALERT)
        if not self._running and self._remaining < self._initial_seconds:
            return QColor(theme.YELLOW)
        return QColor(theme.CYAN)

    def set_callbacks(self, on_open_settings=None, on_quit=None) -> None:
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit

    def set_bg_opacity(self, opacity: float) -> None:
        self._bg_opacity = max(0.15, min(1.0, float(opacity)))
        self.update()

    def _format_time(self) -> str:
        total = max(0, int(math.ceil(self._remaining)))
        mins, secs = divmod(total, 60)
        return f"{mins:02d}:{secs:02d}"

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.25, max(0.0, now - self._last_tick))
        self._last_tick = now

        if self._running and not self._finished:
            self._remaining -= dt
            if self._remaining <= 0.0:
                self._remaining = 0.0
                self._running = False
                self._finished = True
                QApplication.beep()

        target = float(self._full_size if self._expanded else self._compact_size)
        if abs(target - self._current_size) > 0.5:
            old_center = self.geometry().center()
            self._current_size += (target - self._current_size) * 0.22
            s = int(round(self._current_size))
            self.resize(s, s)
            self.move(old_center.x() - s // 2, old_center.y() - s // 2)

        self.update()

    def _adjust_minutes(self, delta: int) -> None:
        if self._running:
            return
        new_sec = max(
            self.MIN_SECONDS,
            min(self.MAX_SECONDS, self._initial_seconds + delta * 60),
        )
        self._initial_seconds = new_sec
        self._remaining = float(new_sec)
        self._finished = False
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint_impl(painter)
        finally:
            painter.end()

    def _paint_impl(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        side = min(w, h)
        pad = 8.0
        outer = QRectF((w - side) / 2.0 + pad, (h - side) / 2.0 + pad, side - pad * 2, side - pad * 2)

        # Background disc (semi-transparent)
        bg = QColor(theme.BG.red(), theme.BG.green(), theme.BG.blue(), int(round(self._bg_opacity * 255)))
        accent = QColor(theme.CYAN)
        if self._finished:
            pulse = (math.sin(time.monotonic() * 6.0) + 1.0) * 0.5
            accent = QColor(theme.ALERT)
            alpha = int(round(min(0.95, self._bg_opacity + 0.15) * 255))
            bg = QColor(
                int(theme.BG.red() * (1 - pulse * 0.45) + theme.ALERT.red() * (pulse * 0.45)),
                int(theme.BG.green() * (1 - pulse * 0.45) + theme.ALERT.green() * (pulse * 0.45)),
                int(theme.BG.blue() * (1 - pulse * 0.45) + theme.ALERT.blue() * (pulse * 0.45)),
                alpha,
            )
        elif not self._running and self._remaining < self._initial_seconds:
            accent = QColor(theme.YELLOW)

        painter.setPen(QPen(theme.BORDER, 1.5))
        painter.setBrush(bg)
        painter.drawEllipse(outer)

        # Progress track & arc
        track_pen = QPen(QColor(255, 255, 255, 28), max(3.0, side * 0.028))
        track_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        arc_rect = outer.adjusted(6, 6, -6, -6)
        painter.setPen(track_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(arc_rect)

        ratio = (
            max(0.0, min(1.0, self._remaining / self._initial_seconds))
            if self._initial_seconds > 0
            else 0.0
        )
        prog_pen = QPen(accent, max(3.0, side * 0.028))
        prog_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(prog_pen)
        painter.drawArc(arc_rect, 90 * 16, int(-ratio * 360 * 16))

        # Label
        if self._expanded:
            lbl_font = QFont("JetBrains Mono", max(7, int(side * 0.045)), QFont.Weight.Bold)
            lbl_font.setStyleHint(QFont.StyleHint.Monospace)
            painter.setFont(lbl_font)
            painter.setPen(theme.TEXT_MUTED)
            painter.drawText(
                QRectF(outer.left(), outer.top() + outer.height() * 0.18, outer.width(), outer.height() * 0.14),
                Qt.AlignmentFlag.AlignCenter,
                self._label,
            )

        # Main countdown readout (sized so - / + buttons never overlap)
        time_font = QFont(
            "JetBrains Mono",
            max(12, int(side * (0.125 if self._expanded else 0.21))),
            QFont.Weight.Bold,
        )
        time_font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(time_font)
        painter.setPen(theme.TEXT if not self._finished else theme.ALERT)
        time_y = outer.top() + outer.height() * (0.31 if self._expanded else 0.24)
        time_h = outer.height() * (0.28 if self._expanded else 0.52)
        painter.drawText(
            QRectF(outer.left(), time_y, outer.width(), time_h),
            Qt.AlignmentFlag.AlignCenter,
            self._format_time(),
        )

        # Expanded controls
        if self._expanded:
            cx = outer.center().x()
            cy = time_y + time_h / 2.0
            btn_w = outer.width() * 0.34
            btn_h = max(20.0, outer.height() * 0.10)
            sm_s = max(20.0, outer.height() * 0.10)

            self._btn_minus_rect = QRectF(outer.left() + outer.width() * 0.08, cy - sm_s / 2.0, sm_s, sm_s)
            self._btn_plus_rect = QRectF(outer.right() - outer.width() * 0.08 - sm_s, cy - sm_s / 2.0, sm_s, sm_s)
            self._btn_start_rect = QRectF(cx - btn_w / 2.0, outer.top() + outer.height() * 0.63, btn_w, btn_h)
            self._btn_reset_rect = QRectF(cx - btn_w / 2.0, outer.top() + outer.height() * 0.76, btn_w, btn_h)

            btn_font = QFont("JetBrains Mono", max(7, int(side * 0.04)), QFont.Weight.DemiBold)
            btn_font.setStyleHint(QFont.StyleHint.Monospace)
            painter.setFont(btn_font)

            if not self._running:
                self._draw_button(painter, self._btn_minus_rect, "−", theme.BORDER, theme.TEXT_MUTED)
                self._draw_button(painter, self._btn_plus_rect, "+", theme.BORDER, theme.TEXT_MUTED)

            start_lbl = "RESET" if self._finished else ("PAUSE" if self._running else "START")
            self._draw_button(painter, self._btn_start_rect, start_lbl, accent, accent)
            self._draw_button(painter, self._btn_reset_rect, "CLEAR", theme.BORDER, theme.TEXT_MUTED)
        else:
            self._btn_start_rect = QRectF()
            self._btn_reset_rect = QRectF()
            self._btn_minus_rect = QRectF()
            self._btn_plus_rect = QRectF()

    def _draw_button(
        self,
        painter: QPainter,
        rect: QRectF,
        text: str,
        border_color: QColor,
        text_color: QColor,
    ) -> None:
        painter.setPen(QPen(border_color, 1.0))
        painter.setBrush(theme.SURFACE_SOFT)
        painter.drawRect(rect)
        painter.setPen(text_color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)

        act_toggle = QAction("Pause" if self._running else "Start", menu)
        act_toggle.triggered.connect(self.toggle_running)
        menu.addAction(act_toggle)

        act_reset = QAction("Reset", menu)
        act_reset.triggered.connect(self.reset)
        menu.addAction(act_reset)

        act_size = QAction("Compact Mode" if self._expanded else "Expanded Mode", menu)
        act_size.triggered.connect(self.toggle_expanded)
        menu.addAction(act_size)

        menu.addSeparator()
        for mins in (5, 15, 25, 45, 60):
            act = QAction(f"Preset: {mins} min", menu)
            act.triggered.connect(lambda _=False, m=mins: self.set_minutes(m))
            menu.addAction(act)

        menu.addSeparator()
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)
        act_hide = QAction("Hide Timer", menu)
        act_hide.triggered.connect(self.hide)
        menu.addAction(act_hide)
        if self._on_quit:
            act_quit = QAction("Quit App", menu)
            act_quit.triggered.connect(self._on_quit)
            menu.addAction(act_quit)

        menu.exec(global_pos)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            return

        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            if self._expanded:
                if self._btn_start_rect.contains(pos):
                    self.toggle_running()
                    return
                if self._btn_reset_rect.contains(pos):
                    self.reset()
                    return
                if not self._running and self._btn_minus_rect.contains(pos):
                    self._adjust_minutes(-1)
                    return
                if not self._running and self._btn_plus_rect.contains(pos):
                    self._adjust_minutes(1)
                    return

            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._dragging = False

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position()
            # Never minimize when rapidly clicking -, +, START, or CLEAR
            if self._expanded and (
                self._btn_minus_rect.contains(pos)
                or self._btn_plus_rect.contains(pos)
                or self._btn_start_rect.contains(pos)
                or self._btn_reset_rect.contains(pos)
            ):
                if not self._running and self._btn_minus_rect.contains(pos):
                    self._adjust_minutes(-1)
                elif not self._running and self._btn_plus_rect.contains(pos):
                    self._adjust_minutes(1)
                return
            self.toggle_expanded()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._running:
            return
        delta = 1 if event.angleDelta().y() > 0 else -1
        self._adjust_minutes(delta)
