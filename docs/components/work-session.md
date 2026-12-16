# Work session

## What it does
Opens the work apps and places them (Win32, DPI aware). boot.py runs it after the greeting, behind the topmost HUD, and waits for it before closing the HUD.

## Config
Apps in `config.json` → `work_session.apps`:
- Spotify → laptop
- Codex (Store app, window process is `ChatGPT.exe`) → left HP
- Claude desktop app (Claude Code) → right HP

## Monitor names
`laptop` = primary, `left`/`right` = outer external screens by x position (left HP is at x=-3840, right HP at x=-1920).

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
