# desktop-overlays

![desktop-overlays banner](docs/banner.png)

Lightweight, always-on-top **PySide6 (Qt 6)** desktop overlays combining modernized versions of `timer` and `keystroke` into one clean package with per-pixel translucency, a system tray controller, and privacy-first defaults.

## Included Overlays

- **Circular Timer (`--timer`)** — Smooth anti-aliased countdown ring, drag-to-move, scroll-wheel minute adjust, compact/expanded double-click toggle, Pomodoro presets (`5 / 15 / 25 / 45 / 60 min`), click-through lock, and pulsing finish alert.
- **Edge Progress Bar (`--edge-bar`)** — Ultra-thin 4px click-through screen-top progress strip synced to the Circular Timer.
- **Keystroke HUD (`--keystroke`)** — Floating key-combo pills (`CTRL + SHIFT + K`) with horizontal/vertical layout, position modes (`bottom_center`, `corner`, `near_cursor`), Include/Exclude/Combos-Only filters, and Windows active-window-title privacy auto-pause.
  - **Privacy defaults:** Never writes keystrokes to disk, makes zero network calls, and supports instant pause/redact from the tray or right-click menu.
  - Uses the optional `keyboard` library for global capture when installed; otherwise works in local window-focus mode with zero extra dependencies.
- **Screen Ruler (`--ruler`)** — Translucent pixel/mm/in ruler with right-click rotate (`H`/`V`) and length presets.
- **Color Picker Loupe (`--picker`)** — Magnified screen eyedropper sampling under the cursor with double-click copy (`HEX` / `RGB` / `HSL`) and zoom presets.
- **Focus Dimmer (`--dimmer`)** — DPI-aware click-through spotlight that softly dims everything outside the active Windows foreground window.
- **Quick Pin Note (`--note`)** — Minimal translucent sticky strip auto-saved locally outside git (`~/.config/desktop-overlays/quick_note.txt`).
- **Alignment Crosshair (`--crosshair`)** — Click-through full-screen dashed H/V guides following the cursor with live `(x, y)` readout.
- **Mic / Cam Status Dot (`--privacy-dot`)** — Minimal pill showing when Windows reports an app actively using your microphone or camera (read-only `winreg` ConsentStore check; zero media access).
- **Settings Dialog (`--settings`)** — Always-on-top 6-tab Qt 6 config editor (`Timer`, `Keystroke`, `Ruler`, `Picker`, `Dimmer`, `Pin Note`) saved to `~/.config/desktop-overlays/settings.json`.

## Quick Start

```powershell
python -m pip install -r requirements.txt
python -m desktop_overlays.main
```

Launch a specific overlay directly:

```powershell
python -m desktop_overlays.main --timer --minutes 25 --label "DEEP WORK" --autostart
python -m desktop_overlays.main --keystroke --horizontal --right
```

Optional global keystroke capture (Windows/Linux; runs only while the HUD is active and unpaused):

```powershell
python -m pip install ".[global-hook]"
```

## Controls

- **Drag** any overlay to reposition it (unless Click-Through is enabled from the tray menu).
- **Double-click** the Circular Timer to toggle compact / expanded size.
- **Scroll wheel** over the Timer (when stopped) to adjust minutes.
- **Right-click** the Timer or use the **System Tray icon** to toggle overlays, presets, Pause Capture, Click-Through, or Quit.
