"""Local persistent settings for desktop-overlays.

Stored outside the git repository at ~/.config/desktop-overlays/settings.json.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List


DEFAULT_AUTO_PAUSE_TITLES = [
    "1password",
    "bitwarden",
    "keepass",
    "lastpass",
    "dashlane",
    "password",
    "sign in",
    "login",
    "inprivate",
    "incognito",
]


def config_path() -> Path:
    return Path.home() / ".config" / "desktop-overlays" / "settings.json"


@dataclass
class OverlayConfig:
    # Keystroke HUD
    ks_horizontal: bool = False
    ks_right_aligned: bool = False
    ks_hold_seconds: float = 0.65
    ks_fade_seconds: float = 0.85
    ks_max_keys: int = 8
    ks_font_size: int = 11
    ks_opacity: float = 0.92
    ks_position_mode: str = "bottom_center"  # corner | bottom_center | near_cursor
    ks_filter_mode: str = "all"  # all | combos_only | include | exclude
    ks_include_keys: List[str] = field(default_factory=lambda: ["ctrl", "alt", "win", "f1", "f2", "f3", "f4", "f5"])
    ks_exclude_keys: List[str] = field(default_factory=lambda: ["backspace"])
    ks_auto_pause_enabled: bool = True
    ks_auto_pause_titles: List[str] = field(default_factory=lambda: list(DEFAULT_AUTO_PAUSE_TITLES))

    # Timer & Edge Bar
    timer_minutes: int = 25
    timer_size: int = 240
    timer_label: str = "FOCUS"
    timer_bg_opacity: float = 0.72
    edge_bar_enabled: bool = False

    # Screen Ruler
    ruler_unit: str = "px"  # px | mm | in
    ruler_vertical: bool = False
    ruler_length: int = 640

    # Color Picker, Focus Dimmer & Quick Note
    picker_zoom: int = 10
    picker_format: str = "hex"  # hex | rgb | hsl
    dimmer_opacity: float = 0.48
    note_opacity: float = 0.92

    def normalized(self) -> "OverlayConfig":
        self.ks_hold_seconds = max(0.1, min(8.0, float(self.ks_hold_seconds)))
        self.ks_fade_seconds = max(0.1, min(5.0, float(self.ks_fade_seconds)))
        self.ks_max_keys = max(1, min(14, int(self.ks_max_keys)))
        self.ks_font_size = max(8, min(28, int(self.ks_font_size)))
        self.ks_opacity = max(0.25, min(1.0, float(self.ks_opacity)))
        if self.ks_position_mode not in ("corner", "bottom_center", "near_cursor"):
            self.ks_position_mode = "bottom_center"
        if self.ks_filter_mode not in ("all", "combos_only", "include", "exclude"):
            self.ks_filter_mode = "all"
        self.ks_include_keys = [s.strip().lower() for s in self.ks_include_keys if str(s).strip()]
        self.ks_exclude_keys = [s.strip().lower() for s in self.ks_exclude_keys if str(s).strip()]
        self.ks_auto_pause_titles = [s.strip().lower() for s in self.ks_auto_pause_titles if str(s).strip()]
        self.timer_minutes = max(1, min(90, int(self.timer_minutes)))
        self.timer_size = max(140, min(520, int(self.timer_size)))
        self.timer_label = (str(self.timer_label or "FOCUS").strip().upper())[:18] or "FOCUS"
        self.timer_bg_opacity = max(0.15, min(1.0, float(self.timer_bg_opacity)))
        if self.ruler_unit not in ("px", "mm", "in"):
            self.ruler_unit = "px"
        self.ruler_length = max(240, min(1800, int(self.ruler_length)))
        self.picker_zoom = max(4, min(20, int(self.picker_zoom)))
        if self.picker_format not in ("hex", "rgb", "hsl"):
            self.picker_format = "hex"
        self.dimmer_opacity = max(0.1, min(0.85, float(self.dimmer_opacity)))
        self.note_opacity = max(0.3, min(1.0, float(self.note_opacity)))
        return self


def load_config() -> OverlayConfig:
    path = config_path()
    if not path.is_file():
        return OverlayConfig()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return OverlayConfig()
        valid_fields = {f for f in OverlayConfig.__dataclass_fields__}
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        return OverlayConfig(**filtered).normalized()
    except Exception:
        return OverlayConfig()


def save_config(cfg: OverlayConfig) -> None:
    cfg.normalized()
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
