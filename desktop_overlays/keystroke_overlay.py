"""Privacy-first floating Keystroke HUD overlay (PySide6 / Qt 6)."""

from __future__ import annotations

import ctypes
import sys
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Set

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QFont, QFontMetricsF, QKeyEvent, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from . import theme
from .config import OverlayConfig

try:
    import keyboard as _keyboard_lib  # type: ignore[import-not-found]
except Exception:
    _keyboard_lib = None


def _get_foreground_window_title() -> str:
    """Best-effort active window title on Windows (zero extra dependencies)."""
    if sys.platform != "win32":
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


@dataclass
class KeyPill:
    text: str
    created_at: float
    pos: float
    target_pos: float
    alpha: float = 1.0
    hold_seconds: float = 0.65


_MOD_MAP = {
    "left shift": "SHIFT",
    "right shift": "SHIFT",
    "shift": "SHIFT",
    "left ctrl": "CTRL",
    "right ctrl": "CTRL",
    "ctrl": "CTRL",
    "left alt": "ALT",
    "right alt": "ALT",
    "alt": "ALT",
    "left windows": "WIN",
    "right windows": "WIN",
    "windows": "WIN",
    "left meta": "WIN",
    "right meta": "WIN",
}


class KeystrokeOverlay(QWidget):
    """Floating translucent keystroke visualizer with privacy filtering."""

    _key_signal = Signal(str, str, bool)  # label, raw_key, is_combo

    def __init__(
        self,
        horizontal: bool = False,
        right_aligned: bool = False,
        paused: bool = False,
        cfg: Optional[OverlayConfig] = None,
        on_open_settings: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__()
        self._cfg = cfg or OverlayConfig(ks_horizontal=horizontal, ks_right_aligned=right_aligned)
        self._horizontal = bool(horizontal or self._cfg.ks_horizontal)
        self._right_aligned = bool(right_aligned or self._cfg.ks_right_aligned)
        self._paused = bool(paused)
        self._auto_paused = False
        self._click_through = False
        self._hook_active = False
        self._on_open_settings = on_open_settings
        self._on_quit = on_quit

        self._pills: List[KeyPill] = []
        self._held_keys: Set[str] = set()
        self._active_mods: Set[str] = set()

        self._dragging = False
        self._drag_offset = QPoint()

        self.setWindowTitle("Keystroke HUD")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._apply_window_geometry()
        self._key_signal.connect(self._handle_key_event)

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        self._sync_hook()

    def apply_config(self, cfg: OverlayConfig) -> None:
        self._cfg = cfg
        self._horizontal = bool(cfg.ks_horizontal)
        self._right_aligned = bool(cfg.ks_right_aligned)
        self._apply_window_geometry()
        if len(self._pills) > cfg.ks_max_keys:
            self._pills = self._pills[-cfg.ks_max_keys:]
        self._layout_pills()
        self.update()

    def _apply_window_geometry(self) -> None:
        if self._horizontal:
            self.resize(680, max(72, self._cfg.ks_font_size * 5 + 32))
        else:
            self.resize(max(290, self._cfg.ks_font_size * 18 + 90), 420)
        self._place_by_mode()

    def _place_by_mode(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        mode = self._cfg.ks_position_mode
        if mode == "bottom_center":
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + geo.height() - self.height() - 32
            self.move(x, y)
        elif mode == "corner":
            x = geo.x() + (geo.width() - self.width() - 32 if self._right_aligned else 32)
            y = geo.y() + geo.height() - self.height() - 48
            self.move(x, y)
        # near_cursor updates dynamically when a key arrives

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def global_hook_available(self) -> bool:
        return _keyboard_lib is not None

    @property
    def click_through(self) -> bool:
        return self._click_through

    def set_paused(self, paused: bool) -> None:
        self._paused = bool(paused)
        if self._paused:
            self._pills.clear()
            self._held_keys.clear()
            self._active_mods.clear()
        self._sync_hook()
        self.update()

    def toggle_paused(self) -> None:
        self.set_paused(not self._paused)

    def set_click_through(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._click_through:
            return
        self._click_through = enabled
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        if was_visible:
            self.show()

    def _sync_hook(self) -> None:
        should_hook = self.isVisible() and not self._paused and _keyboard_lib is not None
        if should_hook and not self._hook_active:
            try:
                _keyboard_lib.hook(self._on_global_event)
                self._hook_active = True
            except Exception:
                self._hook_active = False
        elif not should_hook and self._hook_active:
            self.stop_hook()

    def stop_hook(self) -> None:
        if self._hook_active and _keyboard_lib is not None:
            try:
                _keyboard_lib.unhook_all()
            except Exception:
                pass
        self._hook_active = False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_hook()

    def hideEvent(self, event) -> None:
        self.stop_hook()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self.stop_hook()
        super().closeEvent(event)

    def _is_window_sensitive(self) -> bool:
        if not self._cfg.ks_auto_pause_enabled or not self._cfg.ks_auto_pause_titles:
            return False
        title = _get_foreground_window_title().lower()
        if not title:
            return False
        return any(kw in title for kw in self._cfg.ks_auto_pause_titles)

    def _passes_filter(self, raw_key: str, mods: List[str], is_combo: bool) -> bool:
        mode = self._cfg.ks_filter_mode
        k = raw_key.lower()
        mod_set = {m.lower() for m in mods}
        if mode == "combos_only":
            return is_combo
        if mode == "include":
            inc = set(self._cfg.ks_include_keys)
            return k in inc or bool(mod_set & inc)
        if mode == "exclude":
            exc = set(self._cfg.ks_exclude_keys)
            if k in exc or (mod_set & exc):
                return False
            return True
        return True

    def _on_global_event(self, evt) -> None:
        if self._paused or evt is None or not getattr(evt, "name", None):
            return
        name = str(evt.name).lower()
        event_type = getattr(evt, "event_type", "")

        if event_type == "down":
            if name in self._held_keys:
                return
            self._held_keys.add(name)
            if name in _MOD_MAP:
                self._active_mods.add(_MOD_MAP[name])
                return
            mods = [m for m in ("CTRL", "SHIFT", "ALT", "WIN") if m in self._active_mods]
            is_combo = bool(mods)
            if not self._passes_filter(name, mods, is_combo):
                return
            label = name.upper() if len(name) <= 10 else name[:10].upper()
            if is_combo:
                label = " + ".join(mods + [label])
            self._key_signal.emit(label, name, is_combo)
        elif event_type == "up":
            self._held_keys.discard(name)
            if name in _MOD_MAP:
                self._active_mods.discard(_MOD_MAP[name])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Fallback local key display when `keyboard` is not installed."""
        if self._paused or self._hook_active or event.isAutoRepeat():
            return
        mods = []
        m = event.modifiers()
        if m & Qt.KeyboardModifier.ControlModifier:
            mods.append("CTRL")
        if m & Qt.KeyboardModifier.ShiftModifier:
            mods.append("SHIFT")
        if m & Qt.KeyboardModifier.AltModifier:
            mods.append("ALT")
        if m & Qt.KeyboardModifier.MetaModifier:
            mods.append("WIN")

        key = event.key()
        if key in (
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
        ):
            return
        txt = event.text().strip()
        if not txt:
            txt = {
                Qt.Key.Key_Space: "space",
                Qt.Key.Key_Return: "enter",
                Qt.Key.Key_Enter: "enter",
                Qt.Key.Key_Backspace: "backspace",
                Qt.Key.Key_Tab: "tab",
                Qt.Key.Key_Escape: "esc",
                Qt.Key.Key_Left: "left",
                Qt.Key.Key_Right: "right",
                Qt.Key.Key_Up: "up",
                Qt.Key.Key_Down: "down",
            }.get(key, f"key_{key}")

        is_combo = bool(mods)
        if not self._passes_filter(txt, mods, is_combo):
            return
        label = " + ".join(mods + [txt.upper()]) if is_combo else txt.upper()
        self._handle_key_event(label, txt.lower(), is_combo)

    def _handle_key_event(self, label: str, _raw_key: str, _is_combo: bool) -> None:
        if self._paused:
            return
        if self._is_window_sensitive():
            self._auto_paused = True
            self._pills.clear()
            self.update()
            return
        self._auto_paused = False
        if self._cfg.ks_position_mode == "near_cursor":
            cp = QCursor.pos()
            screen = QApplication.screenAt(cp) or QApplication.primaryScreen()
            if screen is not None:
                geo = screen.availableGeometry()
                nx = max(geo.x(), min(geo.x() + geo.width() - self.width(), cp.x() - self.width() // 2))
                ny = max(geo.y(), min(geo.y() + geo.height() - self.height(), cp.y() - self.height() - 18))
                self.move(nx, ny)
        self._append_key(label)

    def _append_key(self, label: str) -> None:
        now = time.monotonic()
        if self._pills and self._pills[-1].text == label and (now - self._pills[-1].created_at) < 0.25:
            self._pills[-1].created_at = now
            self._pills[-1].alpha = 1.0
            return

        pill = KeyPill(
            text=label,
            created_at=now,
            pos=0.0,
            target_pos=0.0,
            hold_seconds=self._cfg.ks_hold_seconds,
        )
        self._pills.append(pill)
        if len(self._pills) > self._cfg.ks_max_keys:
            self._pills = self._pills[-self._cfg.ks_max_keys:]
        self._layout_pills()
        self.update()

    def _layout_pills(self) -> None:
        font = QFont("JetBrains Mono", self._cfg.ks_font_size, QFont.Weight.Bold)
        font.setStyleHint(QFont.StyleHint.Monospace)
        fm = QFontMetricsF(font)
        gap = 10.0
        cursor = 14.0
        for pill in reversed(self._pills):
            pw = max(44.0, fm.horizontalAdvance(pill.text) + 26.0)
            ph = max(30.0, fm.height() + 14)
            pill.target_pos = cursor
            if pill.pos == 0.0:
                pill.pos = pill.target_pos
            cursor += (pw + gap) if self._horizontal else (ph + gap)

    def _on_tick(self) -> None:
        if not self._pills and not self._paused and not self._auto_paused:
            return
        now = time.monotonic()
        fade = max(0.1, self._cfg.ks_fade_seconds)
        kept: List[KeyPill] = []
        for pill in self._pills:
            age = now - pill.created_at
            if age > pill.hold_seconds:
                pill.alpha = max(0.0, 1.0 - (age - pill.hold_seconds) / fade)
            pill.pos += (pill.target_pos - pill.pos) * 0.25
            if pill.alpha > 0.01:
                kept.append(pill)
        if len(kept) != len(self._pills):
            self._pills = kept
            self._layout_pills()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        try:
            self._paint_impl(painter)
        finally:
            painter.end()

    def _paint_impl(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        font = QFont("JetBrains Mono", self._cfg.ks_font_size, QFont.Weight.Bold)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)
        fm = QFontMetricsF(font)

        if self._paused or self._auto_paused or (not self._pills and not self._hook_active):
            if self._paused:
                status = "HUD PAUSED"
                accent = theme.YELLOW
            elif self._auto_paused:
                status = "PRIVACY AUTO-PAUSE"
                accent = theme.MAGENTA
            else:
                status = "LOCAL KEY MODE · RIGHT-CLICK MENU"
                accent = theme.TEXT_MUTED
            rect = QRectF(12, 12, fm.horizontalAdvance(status) + 26, max(30.0, fm.height() + 14))
            painter.setPen(QPen(accent, 1.0))
            painter.setBrush(theme.SURFACE)
            painter.drawRect(rect)
            painter.setPen(accent)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, status)
            return

        for pill in self._pills:
            tw = fm.horizontalAdvance(pill.text)
            pw = max(44.0, tw + 26.0)
            ph = max(30.0, fm.height() + 14)
            if self._horizontal:
                x = (self.width() - pw - pill.pos) if self._right_aligned else pill.pos
                y = (self.height() - ph) / 2.0
            else:
                x = (self.width() - pw - 14.0) if self._right_aligned else 14.0
                y = self.height() - ph - pill.pos

            rect = QRectF(x, y, pw, ph)
            alpha_f = pill.alpha * self._cfg.ks_opacity
            bg = QColor(theme.SURFACE.red(), theme.SURFACE.green(), theme.SURFACE.blue(), int(alpha_f * 235))
            border = QColor(theme.CYAN.red(), theme.CYAN.green(), theme.CYAN.blue(), int(alpha_f * 195))
            fg = QColor(theme.TEXT.red(), theme.TEXT.green(), theme.TEXT.blue(), int(alpha_f * 255))

            painter.setPen(QPen(border, 1.0))
            painter.setBrush(bg)
            painter.drawRect(rect)
            painter.setPen(fg)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, pill.text)

    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(theme.MENU_QSS)

        act_pause = QAction("Resume Capture" if self._paused else "Pause Capture", menu)
        act_pause.triggered.connect(self.toggle_paused)
        menu.addAction(act_pause)

        menu.addSeparator()
        for mode, label in (
            ("all", "Filter: All Keys"),
            ("combos_only", "Filter: Combos Only"),
            ("include", "Filter: Include List"),
            ("exclude", "Filter: Exclude List"),
        ):
            act = QAction(label, menu, checkable=True)
            act.setChecked(self._cfg.ks_filter_mode == mode)
            act.triggered.connect(lambda _=False, m=mode: self._set_filter_mode(m))
            menu.addAction(act)

        menu.addSeparator()
        if self._on_open_settings:
            act_set = QAction("Settings…", menu)
            act_set.triggered.connect(self._on_open_settings)
            menu.addAction(act_set)

        act_hide = QAction("Hide Keystroke HUD", menu)
        act_hide.triggered.connect(self.hide)
        menu.addAction(act_hide)

        if self._on_quit:
            act_quit = QAction("Quit App", menu)
            act_quit.triggered.connect(self._on_quit)
            menu.addAction(act_quit)

        menu.exec(global_pos)

    def _set_filter_mode(self, mode: str) -> None:
        self._cfg.ks_filter_mode = mode
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        self._dragging = False
