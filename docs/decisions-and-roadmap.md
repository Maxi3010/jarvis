# Decisions and roadmap

## Decisions so far
- Jarvis speaks **English**, calls me **Maximilian** (not "Sir")
- Voice: British neural voice (edge-tts `en-GB-RyanNeural`), not a clone of the actor's voice
- Song: `spotify:track:08mG3Y1vljYA6bvDt4Wqkj` (Back in Black, AC/DC)
- No custom boot logo (would need Secure Boot off) – the show starts after login
- No paid APIs for now; the AI brain should run through my Claude subscription (Claude Code), not an API key
- Python stays the main language (speech/AI libraries); may package as one .exe with PyInstaller later

## Roadmap
1. ✅ Boot show
2. ✅ Double clap trigger (autostart installed, laptop mic calibrated and tested live). Watch: after one reboot the listener task ended with 0xC000013A without logging
3. ✅ Work session: Spotify / Codex / Claude Code arranged on the three monitors
4. Brain: Claude via Claude Code with my subscription – talking works (`brain.py`); next: tools/actions (open apps, Spotify), faster first audio
5. Local speech recognition (Whisper) + wake word "Jarvis"
6. Optional ElevenLabs voice

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
