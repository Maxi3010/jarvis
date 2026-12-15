# JARVIS – project notes for Claude Code

Iron Man style startup for my Windows laptop: a boot show at login (HUD on all monitors, "Back in Black" on Spotify, Jarvis greets me) and later a real voice assistant.

## Machine
- Gigabyte G5 KD, i5-11400H, 16 GB RAM, Intel UHD + (most likely) RTX 3060, Windows 11 Pro, Secure Boot on
- Laptop screen 1920x1080 @ 144 Hz plus two HP Z24n monitors
- Spotify Premium, Chrome and Edge installed
- Project lives in `C:\Users\maxim\Projects\jarvis`, Python venv in `.venv`

## Decisions so far
- Jarvis speaks **English**, calls me **Maximilian** (not "Sir")
- Voice: British neural voice (edge-tts `en-GB-RyanNeural`), not a clone of the actor's voice
- Song: `spotify:track:08mG3Y1vljYA6bvDt4Wqkj` (Back in Black, AC/DC)
- No custom boot logo (would need Secure Boot off) – the show starts after login
- No paid APIs for now; the AI brain later should run through my Claude subscription (Claude Code), not an API key
- Python stays the main language (speech/AI libraries); may package as one .exe with PyInstaller later

## Files
- `boot.py` – collects stats + weather, writes `hud/stats.js`, opens HUD windows, starts Spotify, speaks the greeting, closes the HUD
- `hud/index.html` – the HUD (`?role=main|side&idx=N`), sets `document.title = "JARVIS-HUD-<idx>"` so boot.py can find each window
- `spotify_api.py` – Spotify Web API (PKCE login, no secret; `--login`, `--test`). Needed because a `spotify:` link never starts the song. Token in `.cache/spotify_token.json`, client ID in `config.json`
- `clap_trigger.py` – double-clap listener (sounddevice + numpy, no recording), starts boot.py. Follows the Windows default mic (I switch between mics depending on what's connected), checks every 3 s and reopens the stream; waits if there is no mic. Logs to `.cache/clap.log`. `--calibrate` measures the current mic (quiet / clap / talk) and saves `threshold`+`sharpness` under its name in `config.json` → `clap.mics` (note: rewrites config.json with indent 2). Background level = median of the last second (a loud first clap must not hide a quieter second one). Claps are ignored while the default speakers play ≥ 0.1 peak in the last 1 s (pycaw IAudioMeterInformation) – music from the laptop speakers falsely restarted the show
- Laptop mic: with the generic Microsoft HDA driver it picked up almost nothing (claps ~0.005 peak). Fixed 2026-12-09 by installing Gigabyte's Realtek driver 6.0.9254.1; now "Mikrofon (Realtek(R) Audio)" at 80 %, calibrated to threshold 0.054. The second clap often arrives much quieter than the first
- `work_session.py` – opens the work apps and places them (Win32, DPI aware). boot.py runs it after the greeting, behind the topmost HUD, and waits for it before closing the HUD. Apps in `config.json` → `work_session.apps`: Spotify → laptop, Codex (Store app, window process is `ChatGPT.exe`) → left HP, Claude desktop app (Claude Code) → right HP. Monitor names: `laptop` = primary, `left`/`right` = outer external screens by x position (left HP is at x=-3840, right HP at x=-1920)
- `brain.py` – the brain: ONE persistent Claude Code process (`claude -p --input-format stream-json --output-format stream-json --include-partial-messages`), fed one JSON line per question, so the ~3 s CLI start happens once and Claude keeps the conversation. Runs in empty `.cache/brain` with `--tools ""`, `--strict-mcp-config`, `--setting-sources ""` and its own `--system-prompt` (persona). `--bare` is faster but only works with an API key, not the subscription. Streams sentences into a `Speaker` (edge-tts + pygame, synthesizes the next sentence while one plays). Measured: voice starts ~4–5 s after a question (Claude first sentence ~1–2 s + edge-tts ~1–1.5 s). `python brain.py` = typed chat with voice. `brain.second_brain` in config.json adds the Personal Assistant second-brain MCP server (read-only: `daily_brief`, `google_agenda`, note search) via `--mcp-config` + `--allowedTools`. Claude Code 2.1.16x in -p mode only sees MCP tools that are up before the first question, so the first question waits until ~6 s after start (`MCP_STARTUP_SECONDS`). Without that wait it invented a whole fake agenda
- `config.json` – all settings incl. `brain`, `clap` and `work_session` sections
- `scripts/setup.ps1`, `scripts/install-autostart.ps1` (`-NoClap`), `scripts/uninstall-autostart.ps1`
- `README.md` (English) + `README.de.md` (German) – keep both in sync

## Performance rules (the first version was laggy)
- All HUD windows share ONE Chrome process/profile; boot.py makes them borderless fullscreen via Win32 (`place_hud_windows`)
- Chrome draws its own title bar, so `--kiosk` is still needed; kiosk puts every window on the primary monitor and `place_hud_windows` then moves each one (topmost) to its screen
- The two HP monitors hang on a USB display adapter ("Trigger 6 External Graphics"), not the RTX: every changing pixel there costs CPU. Keep side screens calm (text streams move in steps, no scanline)
- Measured 2026-12-09: laptop screen alone 144 fps; all three 130 fps with single hitches up to ~50 ms, Chrome ~2 CPU threads
- Chrome is started with `--force_high_performance_gpu`
- Only animate `transform`/`opacity`; every rotating ring is its own `.layer` div. No SVG/CSS blur filters or drop-shadows on animated elements, no animating `top`/`width`

## Roadmap
1. ✅ Boot show
2. ✅ Double clap trigger (autostart installed, laptop mic calibrated and tested live). Watch: after one reboot the listener task ended with 0xC000013A without logging
3. ✅ Work session: Spotify / Codex / Claude Code arranged on the three monitors
4. Brain: Claude via Claude Code with my subscription – talking works (`brain.py`); next: tools/actions (open apps, Spotify), faster first audio
5. Local speech recognition (Whisper) + wake word "Jarvis"
6. Optional ElevenLabs voice

## Working with me
- Ask before deleting or changing existing files; adding new files is fine
- Folder/file names in English
- Texts should sound human, not like AI
- No AI attribution in commits or PRs (no Co-Authored-By, no "Generated with")
- GitHub repo: English first, German second
