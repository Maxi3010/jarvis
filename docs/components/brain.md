# Brain

## What it does
Jarvis's voice brain. `python brain.py` = typed chat with voice.

## How it works
- ONE persistent Claude Code process (`claude -p --input-format stream-json --output-format stream-json --include-partial-messages`), fed one JSON line per question, so the ~3 s CLI start happens once and Claude keeps the conversation.
- Runs in empty `.cache/brain` with `--tools ""`, `--strict-mcp-config`, `--setting-sources ""` and its own `--system-prompt` (persona).
- Streams sentences into a `Speaker` (edge-tts + pygame, synthesizes the next sentence while one plays).
- `brain.second_brain` in `config.json` adds the Personal Assistant second-brain MCP server (read-only: `daily_brief`, `google_agenda`, note search) via `--mcp-config` + `--allowedTools`.

## Gotchas
- `--bare` is faster but only works with an API key, not the subscription.
- Claude Code 2.1.16x in -p mode only sees MCP tools that are up before the first question, so the first question waits until ~6 s after start (`MCP_STARTUP_SECONDS`). Without that wait it invented a whole fake agenda.

## Measured
Voice starts ~4–5 s after a question (Claude first sentence ~1–2 s + edge-tts ~1–1.5 s).

## Next
Tools/actions (open apps, Spotify), faster first audio.

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
