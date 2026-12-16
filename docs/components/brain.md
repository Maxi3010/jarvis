# Brain

## What it does
Jarvis's voice brain. `python brain.py` = typed chat with voice.

## How it works
- ONE persistent Claude Code process (`claude -p --input-format stream-json --output-format stream-json --include-partial-messages`), fed one JSON line per question, so the ~3 s CLI start happens once and Claude keeps the conversation.
- Runs in empty `.cache/brain` with `--tools ""`, `--strict-mcp-config`, `--setting-sources ""` and its own `--system-prompt` (persona).
- Streams sentences into a `Speaker` (edge-tts + pygame, synthesizes the next sentence while one plays).
- `brain.second_brain` in `config.json` adds the Personal Assistant second-brain MCP server (read-only: `daily_brief`, `google_agenda`, note search) via `--mcp-config` + `--allowedTools`.
- `brain.mcp` in `config.json` adds the servers from `mcp.json` (git-ignored, template `mcp.example.json`), here the docs tools of my MCP server (Maxi3010/mcp-mk), and allows only the tools listed in `allowed_tools`. Both sources are passed as one `--mcp-config`. The access code comes only from the `UNIRAG_TOKEN` environment variable, never from a file.
- `--tools ""` does not affect MCP tools.

## Gotchas
- `--bare` is faster but only works with an API key, not the subscription.
- Claude Code 2.1.16x in -p mode only sees MCP tools that are up before the first question, so the first question waits until ~6 s after start (`MCP_STARTUP_SECONDS`). Without that wait it invented a whole fake agenda.
- With `brain.mcp` on, the wait is the longer of the two (`startup_wait_seconds`, default 10 s). Without it the model wrote fake document searches with made-up sources.

## Measured
Voice starts ~4–5 s after a question (Claude first sentence ~1–2 s + edge-tts ~1–1.5 s).

## Next
Tools/actions (open apps, Spotify), faster first audio.

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
