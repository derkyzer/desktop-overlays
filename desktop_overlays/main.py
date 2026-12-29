"""Unified system-tray launcher for desktop-overlays."""

from __future__ import annotations

import argparse
import signal
import sys
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import theme
from .color_picker import ColorPickerOverlay
from .config import OverlayConfig, load_config, save_config
from .crosshair_overlay import CrosshairOverlay
from .edge_bar import EdgeProgressBar
from .focus_dimmer import FocusDimmerOverlay
from .keystroke_overlay import KeystrokeOverlay
from .privacy_dot import PrivacyDotOverlay
from .quick_note import QuickNoteOverlay
from .ruler_overlay import RulerOverlay
from .settings_dialog import SettingsDialog
from .timer_overlay import CircularTimerOverlay


def _build_tray_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(theme.CYAN, 4))
        p.setBrush(theme.BG)
        p.drawEllipse(6, 6, 52, 52)
        p.setPen(QPen(theme.MAGENTA, 4))
        p.drawArc(14, 14, 36, 36, 90 * 16, -240 * 16)
    finally:
        p.end()
    return QIcon(pix)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="desktop-overlays",
        description="Always-on-top PySide6 (Qt 6) circular timer, keystroke HUD, screen ruler, and edge bar.",
    )
    parser.add_argument("--timer", action="store_true", help="Show the circular timer overlay.")
    parser.add_argument("--keystroke", action="store_true", help="Show the keystroke HUD overlay.")
    parser.add_argument("--ruler", action="store_true", help="Show the screen ruler overlay.")
    parser.add_argument("--edge-bar", action="store_true", help="Show the top-edge timer progress bar.")
    parser.add_argument("--picker", action="store_true", help="Show the magnified color picker loupe.")
    parser.add_argument("--dimmer", action="store_true", help="Show the active-window focus dimmer.")
    parser.add_argument("--note", action="store_true", help="Show the quick pin note overlay.")
    parser.add_argument("--crosshair", action="store_true", help="Show full-screen alignment crosshair guides.")
    parser.add_argument("--privacy-dot", action="store_true", help="Show the MIC/CAM active status indicator pill.")
    parser.add_argument("--settings", action="store_true", help="Open the settings dialog on launch.")
    parser.add_argument("--minutes", type=int, default=None, help="Override initial timer minutes (1–90).")
    parser.add_argument("--size", type=int, default=None, help="Override timer diameter in pixels.")
    parser.add_argument("--label", type=str, default=None, help="Override short label shown on the timer.")
    parser.add_argument("--autostart", action="store_true", help="Start the timer immediately.")
    parser.add_argument("--horizontal", action="store_true", help="Horizontal layout for keystroke HUD.")
    parser.add_argument("--right", action="store_true", help="Right-align keystroke HUD pills.")
    parser.add_argument(
        "--start-keystroke-paused",
        action="store_true",
        help="Start keystroke HUD in paused/redacted privacy mode.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config()

    if args.minutes is not None:
        cfg.timer_minutes = args.minutes
    if args.size is not None:
        cfg.timer_size = args.size
    if args.label is not None:
        cfg.timer_label = args.label
    if args.horizontal:
        cfg.ks_horizontal = True
    if args.right:
        cfg.ks_right_aligned = True
    if args.edge_bar:
        cfg.edge_bar_enabled = True
    cfg.normalized()

    any_explicit = (
        args.timer
        or args.keystroke
        or args.ruler
        or args.edge_bar
        or args.picker
        or args.dimmer
        or args.note
        or args.crosshair
        or args.privacy_dot
        or args.settings
    )
    show_timer = args.timer or (not any_explicit)
    show_keystroke = args.keystroke
    show_ruler = args.ruler
    show_edge = args.edge_bar or cfg.edge_bar_enabled
    show_picker = args.picker
    show_dimmer = args.dimmer
    show_note = args.note
    show_crosshair = args.crosshair
    show_privacy_dot = args.privacy_dot

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("desktop-overlays")

    timer = CircularTimerOverlay(
        size=cfg.timer_size,
        initial_minutes=cfg.timer_minutes,
        autostart=args.autostart,
        label=cfg.timer_label,
    )
    timer.set_bg_opacity(cfg.timer_bg_opacity)
    edge_bar = EdgeProgressBar(timer)
    keystroke = KeystrokeOverlay(
        horizontal=cfg.ks_horizontal,
        right_aligned=cfg.ks_right_aligned,
        paused=args.start_keystroke_paused,
        cfg=cfg,
    )
    ruler = RulerOverlay(
        unit=cfg.ruler_unit,
        vertical=cfg.ruler_vertical,
        length=cfg.ruler_length,
    )
    picker = ColorPickerOverlay(zoom=cfg.picker_zoom, copy_format=cfg.picker_format)
    dimmer = FocusDimmerOverlay(opacity=cfg.dimmer_opacity)
    note = QuickNoteOverlay()
    note.setWindowOpacity(cfg.note_opacity)
    crosshair = CrosshairOverlay()
    privacy_dot = PrivacyDotOverlay()

    tray = QSystemTrayIcon(_build_tray_icon(), app)
    tray.setToolTip("desktop-overlays")

    settings_win: Optional[SettingsDialog] = None

    def _quit() -> None:
        keystroke.stop_hook()
        tray.hide()
        app.quit()

    def _apply_config(new_cfg: OverlayConfig) -> None:
        nonlocal cfg
        cfg = new_cfg
        save_config(cfg)
        keystroke.apply_config(cfg)
        timer.set_label(cfg.timer_label)
        timer.set_bg_opacity(cfg.timer_bg_opacity)
        ruler.set_unit(cfg.ruler_unit)
        ruler.set_length(cfg.ruler_length)
        picker._zoom = cfg.picker_zoom
        picker._copy_format = cfg.picker_format
        dimmer.set_dim_opacity(cfg.dimmer_opacity)
        note.setWindowOpacity(cfg.note_opacity)
        edge_bar.setVisible(cfg.edge_bar_enabled)
        act_edge.setChecked(cfg.edge_bar_enabled)

    def _open_settings() -> None:
        nonlocal settings_win
        if settings_win is not None and settings_win.isVisible():
            settings_win.raise_()
            settings_win.activateWindow()
            return
        settings_win = SettingsDialog(cfg, _apply_config, _quit)
        settings_win.show()
        settings_win.raise_()
        settings_win.activateWindow()

    timer.set_callbacks(on_open_settings=_open_settings, on_quit=_quit)
    keystroke._on_open_settings = _open_settings
    keystroke._on_quit = _quit
    ruler._on_open_settings = _open_settings
    ruler._on_quit = _quit
    picker._on_open_settings = _open_settings
    picker._on_quit = _quit
    note._on_open_settings = _open_settings
    note._on_quit = _quit
    privacy_dot._on_open_settings = _open_settings
    privacy_dot._on_quit = _quit

    if show_timer:
        timer.show()
    if show_keystroke:
        keystroke.show()
    if show_ruler:
        ruler.show()
    if show_edge:
        edge_bar.show()
    if show_picker:
        picker.show()
    if show_dimmer:
        dimmer.show()
    if show_note:
        note.show()
    if show_crosshair:
        crosshair.show()
    if show_privacy_dot:
        privacy_dot.show()
    if args.settings:
        _open_settings()

    menu = QMenu()
    menu.setStyleSheet(theme.MENU_QSS)

    act_timer = QAction("Show Circular Timer", menu, checkable=True)
    act_timer.setChecked(show_timer)
    act_timer.triggered.connect(lambda checked: timer.show() if checked else timer.hide())
    menu.addAction(act_timer)

    act_timer_ct = QAction("Timer: Click-Through", menu, checkable=True)
    act_timer_ct.triggered.connect(timer.set_click_through)
    menu.addAction(act_timer_ct)

    act_edge = QAction("Show Edge Progress Bar", menu, checkable=True)
    act_edge.setChecked(show_edge)
    act_edge.triggered.connect(lambda checked: edge_bar.show() if checked else edge_bar.hide())
    menu.addAction(act_edge)

    menu.addSeparator()

    act_ks = QAction("Show Keystroke HUD", menu, checkable=True)
    act_ks.setChecked(show_keystroke)
    act_ks.triggered.connect(lambda checked: keystroke.show() if checked else keystroke.hide())
    menu.addAction(act_ks)

    act_ks_pause = QAction("Keystroke HUD: Pause Capture", menu, checkable=True)
    act_ks_pause.setChecked(keystroke.paused)
    act_ks_pause.triggered.connect(keystroke.set_paused)
    menu.addAction(act_ks_pause)

    act_ks_ct = QAction("Keystroke HUD: Click-Through", menu, checkable=True)
    act_ks_ct.triggered.connect(keystroke.set_click_through)
    menu.addAction(act_ks_ct)

    menu.addSeparator()

    act_ruler = QAction("Show Screen Ruler", menu, checkable=True)
    act_ruler.setChecked(show_ruler)
    act_ruler.triggered.connect(lambda checked: ruler.show() if checked else ruler.hide())
    menu.addAction(act_ruler)

    act_picker = QAction("Show Color Picker Loupe", menu, checkable=True)
    act_picker.setChecked(show_picker)
    act_picker.triggered.connect(lambda checked: picker.show() if checked else picker.hide())
    menu.addAction(act_picker)

    act_dimmer = QAction("Show Focus Dimmer", menu, checkable=True)
    act_dimmer.setChecked(show_dimmer)
    act_dimmer.triggered.connect(lambda checked: dimmer.show() if checked else dimmer.hide())
    menu.addAction(act_dimmer)

    act_note = QAction("Show Quick Pin Note", menu, checkable=True)
    act_note.setChecked(show_note)
    act_note.triggered.connect(lambda checked: note.show() if checked else note.hide())
    menu.addAction(act_note)

    act_cross = QAction("Show Alignment Crosshair", menu, checkable=True)
    act_cross.setChecked(show_crosshair)
    act_cross.triggered.connect(lambda checked: crosshair.show() if checked else crosshair.hide())
    menu.addAction(act_cross)

    act_pdot = QAction("Show MIC / CAM Status Dot", menu, checkable=True)
    act_pdot.setChecked(show_privacy_dot)
    act_pdot.triggered.connect(lambda checked: privacy_dot.show() if checked else privacy_dot.hide())
    menu.addAction(act_pdot)

    menu.addSeparator()

    act_settings = QAction("Settings…", menu)
    act_settings.triggered.connect(_open_settings)
    menu.addAction(act_settings)

    act_quit = QAction("Quit", menu)
    act_quit.triggered.connect(_quit)
    menu.addAction(act_quit)

    tray.setContextMenu(menu)
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()

    app.aboutToQuit.connect(keystroke.stop_hook)

    def _handle_sigint(_sig, _frame) -> None:
        _quit()

    signal.signal(signal.SIGINT, _handle_sigint)
    sig_timer = QTimer()
    sig_timer.setInterval(150)
    sig_timer.timeout.connect(lambda: None)
    sig_timer.start()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
