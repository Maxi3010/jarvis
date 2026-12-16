# Boot show

## What it does
At login: collects stats + weather, writes `hud/stats.js`, opens the HUD windows, starts Spotify, speaks the greeting, runs the work session, closes the HUD.

## Key files
- `boot.py` – the whole sequence, incl. `place_hud_windows`
- `hud/index.html` – the HUD (`?role=main|side&idx=N`), sets `document.title = "JARVIS-HUD-<idx>"` so boot.py can find each window
- `work_session.py` – run by boot.py after the greeting, see `work-session.md`

## How it works
1. Stats + weather → `hud/stats.js`.
2. HUD windows open (one Chrome process, see `hud-performance.md`).
3. Spotify starts "Back in Black" via `spotify_api.py`.
4. Greeting is spoken.
5. `work_session.py` runs behind the topmost HUD; boot.py waits for it, then closes the HUD.

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
