"""Dark-themed always-on-top Qt 6 Settings dialog for desktop-overlays."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import OverlayConfig, config_path

DIALOG_QSS = """
QDialog {
    background-color: #07090d;
    color: #d8e1ea;
    font-family: "JetBrains Mono", Consolas, monospace;
    font-size: 11px;
}
QTabWidget::pane {
    border: 1px solid rgba(255, 255, 255, 0.16);
    background-color: #0c1016;
}
QTabBar::tab {
    background-color: #0c1016;
    color: #8b9bad;
    padding: 7px 11px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    margin-right: 2px;
}
QTabBar::tab:selected {
    color: #00ffff;
    border-bottom-color: #00ffff;
    background-color: #11161f;
}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #07090d;
    color: #f2f6fa;
    border: 1px solid rgba(255, 255, 255, 0.18);
    padding: 4px 6px;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #00ffff;
}
QPushButton {
    background-color: #11161f;
    color: #d8e1ea;
    border: 1px solid rgba(255, 255, 255, 0.2);
    padding: 6px 14px;
    text-transform: uppercase;
}
QPushButton:hover {
    border-color: #00ffff;
    color: #00ffff;
}
QPushButton#saveBtn {
    border-color: #00ffff;
    color: #00ffff;
}
QPushButton#quitBtn {
    border-color: rgba(255, 79, 109, 0.6);
    color: #ff4f6d;
}
QLabel#hint {
    color: #8b9bad;
    font-size: 10px;
}
"""


class SettingsDialog(QDialog):
    """Live always-on-top settings editor persisted to ~/.config/desktop-overlays/settings.json."""

    def __init__(
        self,
        cfg: OverlayConfig,
        on_apply: Callable[[OverlayConfig], None],
        on_quit: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._cfg = cfg
        self._on_apply = on_apply
        self._on_quit = on_quit

        self.setWindowTitle("desktop-overlays — Settings")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.resize(560, 510)
        self.setStyleSheet(DIALOG_QSS)

        root = QVBoxLayout(self)
        tabs = QTabWidget(self)
        root.addWidget(tabs)

        # ---- Tab 1: Timer ----
        timer_tab = QWidget()
        t_form = QFormLayout(timer_tab)

        self.timer_mins = QSpinBox()
        self.timer_mins.setRange(1, 90)
        self.timer_mins.setSuffix(" min")
        t_form.addRow("Default timer:", self.timer_mins)

        self.timer_lbl = QLineEdit()
        self.timer_lbl.setMaxLength(18)
        t_form.addRow("Timer label:", self.timer_lbl)

        self.timer_size = QSpinBox()
        self.timer_size.setRange(140, 520)
        self.timer_size.setSingleStep(10)
        self.timer_size.setSuffix(" px")
        t_form.addRow("Timer diameter:", self.timer_size)

        self.timer_bg_op = QDoubleSpinBox()
        self.timer_bg_op.setRange(0.15, 1.00)
        self.timer_bg_op.setSingleStep(0.05)
        t_form.addRow("Background opacity:", self.timer_bg_op)

        self.edge_bar = QCheckBox("Show top-edge progress bar synced to timer")
        t_form.addRow("Edge bar:", self.edge_bar)

        t_hint = QLabel("Tip: Double-click the timer ring (outside the buttons) to toggle compact mode.")
        t_hint.setObjectName("hint")
        t_hint.setWordWrap(True)
        t_form.addRow(t_hint)

        tabs.addTab(timer_tab, "Timer")

        # ---- Tab 2: Keystroke HUD ----
        ks_tab = QWidget()
        ks_form = QFormLayout(ks_tab)

        self.ks_hold = QDoubleSpinBox()
        self.ks_hold.setRange(0.1, 8.0)
        self.ks_hold.setSingleStep(0.1)
        self.ks_hold.setSuffix(" s")
        ks_form.addRow("Hold duration:", self.ks_hold)

        self.ks_fade = QDoubleSpinBox()
        self.ks_fade.setRange(0.1, 5.0)
        self.ks_fade.setSingleStep(0.1)
        self.ks_fade.setSuffix(" s")
        ks_form.addRow("Fade duration:", self.ks_fade)

        self.ks_max = QSpinBox()
        self.ks_max.setRange(1, 14)
        ks_form.addRow("Max visible keys:", self.ks_max)

        self.ks_font = QSpinBox()
        self.ks_font.setRange(8, 28)
        self.ks_font.setSuffix(" pt")
        ks_form.addRow("Font size:", self.ks_font)

        self.ks_op = QDoubleSpinBox()
        self.ks_op.setRange(0.25, 1.00)
        self.ks_op.setSingleStep(0.05)
        ks_form.addRow("Pill opacity:", self.ks_op)

        self.ks_pos = QComboBox()
        self.ks_pos.addItem("Bottom-Center (above keyboard)", "bottom_center")
        self.ks_pos.addItem("Fixed Corner / Dragged Position", "corner")
        self.ks_pos.addItem("Follow Near Cursor", "near_cursor")
        ks_form.addRow("Position mode:", self.ks_pos)

        self.ks_horiz = QCheckBox("Horizontal pill strip")
        self.ks_right = QCheckBox("Right-align pills")
        ks_form.addRow("Layout:", self.ks_horiz)
        ks_form.addRow("", self.ks_right)

        self.ks_filter = QComboBox()
        self.ks_filter.addItem("All keys", "all")
        self.ks_filter.addItem("Combos only (recommended for demos)", "combos_only")
        self.ks_filter.addItem("Include list only", "include")
        self.ks_filter.addItem("Exclude list", "exclude")
        ks_form.addRow("Key filter mode:", self.ks_filter)

        self.ks_include = QLineEdit()
        self.ks_include.setPlaceholderText("ctrl, alt, win, f1, f2, ...")
        ks_form.addRow("Include keys:", self.ks_include)

        self.ks_exclude = QLineEdit()
        self.ks_exclude.setPlaceholderText("backspace, space, ...")
        ks_form.addRow("Exclude keys:", self.ks_exclude)

        self.ks_autopause = QCheckBox("Auto-pause when sensitive window is focused")
        ks_form.addRow("Privacy:", self.ks_autopause)

        self.ks_titles = QPlainTextEdit()
        self.ks_titles.setMaximumHeight(64)
        self.ks_titles.setPlaceholderText("Comma-separated title keywords (e.g. bitwarden, 1password, password)")
        ks_form.addRow("Pause keywords:", self.ks_titles)

        tabs.addTab(ks_tab, "Keystroke")

        # ---- Tab 3: Ruler ----
        r_tab = QWidget()
        r_form = QFormLayout(r_tab)

        self.ruler_unit = QComboBox()
        self.ruler_unit.addItem("Pixels (px)", "px")
        self.ruler_unit.addItem("Millimeters (mm)", "mm")
        self.ruler_unit.addItem("Inches (in)", "in")
        r_form.addRow("Ruler units:", self.ruler_unit)

        self.ruler_len = QSpinBox()
        self.ruler_len.setRange(180, 2400)
        self.ruler_len.setSingleStep(40)
        self.ruler_len.setSuffix(" px")
        r_form.addRow("Ruler length:", self.ruler_len)

        r_hint = QLabel("Tip: Drag either end of the ruler to extend/shrink it. Right-click to rotate H/V.")
        r_hint.setObjectName("hint")
        r_hint.setWordWrap(True)
        r_form.addRow(r_hint)

        tabs.addTab(r_tab, "Ruler")

        # ---- Tab 4: Color Picker ----
        p_tab = QWidget()
        p_form = QFormLayout(p_tab)

        self.picker_zoom = QSpinBox()
        self.picker_zoom.setRange(4, 20)
        self.picker_zoom.setSuffix("×")
        p_form.addRow("Loupe zoom:", self.picker_zoom)

        self.picker_fmt = QComboBox()
        self.picker_fmt.addItem("HEX (#00FFFF)", "hex")
        self.picker_fmt.addItem("RGB (0, 255, 255)", "rgb")
        self.picker_fmt.addItem("HSL (180, 100%, 50%)", "hsl")
        p_form.addRow("Copy format:", self.picker_fmt)

        p_hint = QLabel("Tip: Double-click the loupe to copy the center pixel color.")
        p_hint.setObjectName("hint")
        p_form.addRow(p_hint)

        tabs.addTab(p_tab, "Picker")

        # ---- Tab 5: Focus Dimmer ----
        d_tab = QWidget()
        d_form = QFormLayout(d_tab)

        self.dimmer_op = QDoubleSpinBox()
        self.dimmer_op.setRange(0.10, 0.85)
        self.dimmer_op.setSingleStep(0.05)
        d_form.addRow("Dimmer opacity:", self.dimmer_op)

        d_hint = QLabel("Spotlight cutout now converts Win32 physical pixels to Qt logical pixels (DPI-aware).")
        d_hint.setObjectName("hint")
        d_hint.setWordWrap(True)
        d_form.addRow(d_hint)

        tabs.addTab(d_tab, "Dimmer")

        # ---- Tab 6: Pin Note ----
        n_tab = QWidget()
        n_form = QFormLayout(n_tab)

        self.note_op = QDoubleSpinBox()
        self.note_op.setRange(0.30, 1.00)
        self.note_op.setSingleStep(0.05)
        n_form.addRow("Note opacity:", self.note_op)

        note_hint = QLabel(
            f"Config: {config_path()}\n"
            "Quick Note auto-saves outside git to:\n~/.config/desktop-overlays/quick_note.txt"
        )
        note_hint.setObjectName("hint")
        note_hint.setWordWrap(True)
        n_form.addRow(note_hint)

        tabs.addTab(n_tab, "Pin Note")

        # ---- Bottom Actions ----
        btns = QHBoxLayout()
        quit_btn = QPushButton("Quit App")
        quit_btn.setObjectName("quitBtn")
        quit_btn.clicked.connect(self._handle_quit)

        reset_btn = QPushButton("Defaults")
        reset_btn.clicked.connect(self._load_defaults)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save & Apply")
        save_btn.setObjectName("saveBtn")
        save_btn.clicked.connect(self._handle_save)

        btns.addWidget(quit_btn)
        btns.addStretch(1)
        btns.addWidget(reset_btn)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        root.addLayout(btns)

        self._populate(cfg)

    def _populate(self, cfg: OverlayConfig) -> None:
        self.timer_mins.setValue(cfg.timer_minutes)
        self.timer_lbl.setText(cfg.timer_label)
        self.timer_size.setValue(cfg.timer_size)
        self.timer_bg_op.setValue(cfg.timer_bg_opacity)
        self.edge_bar.setChecked(cfg.edge_bar_enabled)

        self.ks_hold.setValue(cfg.ks_hold_seconds)
        self.ks_fade.setValue(cfg.ks_fade_seconds)
        self.ks_max.setValue(cfg.ks_max_keys)
        self.ks_font.setValue(cfg.ks_font_size)
        self.ks_op.setValue(cfg.ks_opacity)
        self.ks_pos.setCurrentIndex(max(0, self.ks_pos.findData(cfg.ks_position_mode)))
        self.ks_horiz.setChecked(cfg.ks_horizontal)
        self.ks_right.setChecked(cfg.ks_right_aligned)
        self.ks_filter.setCurrentIndex(max(0, self.ks_filter.findData(cfg.ks_filter_mode)))
        self.ks_include.setText(", ".join(cfg.ks_include_keys))
        self.ks_exclude.setText(", ".join(cfg.ks_exclude_keys))
        self.ks_autopause.setChecked(cfg.ks_auto_pause_enabled)
        self.ks_titles.setPlainText(", ".join(cfg.ks_auto_pause_titles))

        self.ruler_unit.setCurrentIndex(max(0, self.ruler_unit.findData(cfg.ruler_unit)))
        self.ruler_len.setValue(cfg.ruler_length)
        self.picker_zoom.setValue(cfg.picker_zoom)
        self.picker_fmt.setCurrentIndex(max(0, self.picker_fmt.findData(cfg.picker_format)))
        self.dimmer_op.setValue(cfg.dimmer_opacity)
        self.note_op.setValue(cfg.note_opacity)

    def _load_defaults(self) -> None:
        self._populate(OverlayConfig())

    def _handle_save(self) -> None:
        split_csv = lambda s: [p.strip().lower() for p in s.split(",") if p.strip()]
        updated = OverlayConfig(
            ks_horizontal=self.ks_horiz.isChecked(),
            ks_right_aligned=self.ks_right.isChecked(),
            ks_hold_seconds=self.ks_hold.value(),
            ks_fade_seconds=self.ks_fade.value(),
            ks_max_keys=self.ks_max.value(),
            ks_font_size=self.ks_font.value(),
            ks_opacity=self.ks_op.value(),
            ks_position_mode=str(self.ks_pos.currentData()),
            ks_filter_mode=str(self.ks_filter.currentData()),
            ks_include_keys=split_csv(self.ks_include.text()),
            ks_exclude_keys=split_csv(self.ks_exclude.text()),
            ks_auto_pause_enabled=self.ks_autopause.isChecked(),
            ks_auto_pause_titles=split_csv(self.ks_titles.toPlainText()),
            timer_minutes=self.timer_mins.value(),
            timer_size=self.timer_size.value(),
            timer_label=self.timer_lbl.text().strip() or "FOCUS",
            timer_bg_opacity=self.timer_bg_op.value(),
            edge_bar_enabled=self.edge_bar.isChecked(),
            ruler_unit=str(self.ruler_unit.currentData()),
            ruler_length=self.ruler_len.value(),
            picker_zoom=self.picker_zoom.value(),
            picker_format=str(self.picker_fmt.currentData()),
            dimmer_opacity=self.dimmer_op.value(),
            note_opacity=self.note_op.value(),
        ).normalized()
        self._on_apply(updated)
        self.accept()

    def _handle_quit(self) -> None:
        self.close()
        self._on_quit()
