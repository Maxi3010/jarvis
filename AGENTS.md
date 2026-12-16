# JARVIS

Iron Man style startup for my Windows laptop: a boot show at login (HUD on all monitors, "Back in Black" on Spotify, Jarvis greets me) and later a real voice assistant. Python, Windows 11, solo project. Keep changes small and reviewable.

## Project map
- `boot.py` – the boot show (stats, HUD windows, Spotify, greeting)
- `hud/` – the HUD page (`index.html`, generated `stats.js`)
- `clap_trigger.py` – double-clap listener that starts `boot.py`
- `work_session.py` – opens and places the work apps on the three monitors
- `brain.py` – the voice brain (one persistent Claude Code process + edge-tts)
- `documents.py`, `document_speech.ps1`, `DOCUMENTS.md` – document mode against Personal Assistant
- `spotify_api.py` – Spotify Web API (PKCE)
- `config.json` – all settings (`brain`, `clap`, `work_session`, …)
- `scripts/` – setup and autostart install/uninstall (PowerShell)
- `.cache/` – tokens, logs, brain working dir. Never commit
- `docs/` – all project documentation (start at `docs/index.md`)

## Conventions
- Jarvis speaks English and calls me Maximilian (not "Sir").
- No paid APIs. The brain runs through my Claude subscription (Claude Code), not an API key.
- `README.md` (English) and `README.de.md` (German) are kept in sync.
- HUD: only animate `transform`/`opacity`. Read `docs/components/hud-performance.md` before touching `hud/`.

## Gotchas
- `clap_trigger.py --calibrate` rewrites `config.json` with indent 2.
- In `-p` mode Claude Code only sees MCP tools that are up before the first question. Without the startup wait the brain invents a fake agenda.
- The two HP monitors run over a USB display adapter, not the RTX. Every changing pixel there costs CPU.

## Documentation rules (IMPORTANT)
1. Do NOT read source code to get context. Start with `docs/index.md`, then the area index, then the topic doc.
2. Only read code when the docs don't answer the question, or when you are about to edit that specific file.
3. If documentation is missing, outdated or wrong, update it. No doc for the topic? Create one and add it to the area's index.
4. Before finishing, check: did I change behavior the docs describe? If yes, update the docs in the same change.

## Testing rules
- Every major feature ships with unit tests AND at least one integration test (`unittest`, see `test_documents.py`).
- Run the full suite before saying a task is done (`python -m unittest`), and report the result.
- If a test fails, do not delete or weaken it to make it pass. Fix the code, or tell me why the test is wrong.
- Green tests are not done: hardware things (mic, monitors, Spotify, voice) get checked live.

## Workflow
- Ask clarifying questions before writing a plan if anything is ambiguous. Don't assume answers that would change the design.
- Present a plan and wait for my approval before writing code.
- Bugs: find the root cause and explain it, write a test that reproduces the bug first, then fix it.
- Check `git status --short` first and keep existing changes. Claude Code and Codex share this file (`CLAUDE.md` imports `AGENTS.md`).

## Working with me
- Ask before deleting or changing existing files; adding new files is fine
- Folder/file names in English
- Texts should sound human, not like AI
- No AI attribution in commits or PRs (no Co-Authored-By, no "Generated with")
- GitHub repo: English first, German second
