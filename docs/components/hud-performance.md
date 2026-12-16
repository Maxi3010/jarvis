# HUD and performance rules

The first version was laggy. These rules keep it smooth.

## Rules
- All HUD windows share ONE Chrome process/profile; boot.py makes them borderless fullscreen via Win32 (`place_hud_windows`).
- Chrome draws its own title bar, so `--kiosk` is still needed; kiosk puts every window on the primary monitor and `place_hud_windows` then moves each one (topmost) to its screen.
- The two HP monitors hang on a USB display adapter ("Trigger 6 External Graphics"), not the RTX: every changing pixel there costs CPU. Keep side screens calm (text streams move in steps, no scanline).
- Chrome is started with `--force_high_performance_gpu`.
- Only animate `transform`/`opacity`; every rotating ring is its own `.layer` div. No SVG/CSS blur filters or drop-shadows on animated elements, no animating `top`/`width`.

## Measured
- 2026-12-09: laptop screen alone 144 fps; all three 130 fps with single hitches up to ~50 ms, Chrome ~2 CPU threads.

## Key files
- `hud/index.html`, `boot.py` (`place_hud_windows`)

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
