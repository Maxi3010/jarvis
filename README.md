# J.A.R.V.I.S. boot show

[Deutsch](README.de.md)

My laptop starts like Tony Stark's workshop. Log in to Windows and an arc reactor powers up across all my screens, a boot sequence runs through real system data, *Back in Black* kicks in on Spotify, and Jarvis welcomes me home.

This is phase 1 of a bigger project. Next up: a morning briefing from my calendar, then a real voice assistant.

## What happens at login

| Time | What you see / hear |
|------|---------------------|
| 0 s | HUD fades in fullscreen on every monitor, reactor starts charging |
| 0–8 s | Boot log with real values (CPU, RAM, battery, Wi-Fi, weather), diagnostics gauges fill up |
| ~1 s | *Back in Black* starts on Spotify |
| ~8 s | "J.A.R.V.I.S. – SYSTEMS ONLINE" |
| ~9.5 s | Jarvis greets you by name; the music ducks while he talks |
| 24 s | HUD fades out, desktop is yours |

Side monitors get a radar sweep, a live stat and scrolling data streams.

## Double clap

Besides the login, the show also starts when you clap twice. `clap_trigger.py` runs in the background and only looks at how loud each 20 ms slice of microphone audio is. Nothing is recorded or saved.

It always listens on the current Windows default microphone and switches over by itself when you plug in a headset or a Bluetooth mic connects. If no mic is there, it simply waits. What it does ends up in `.cache\clap.log`.

Every mic hears claps differently loud, so calibrate each one you use once. Make it the default mic, then run `.venv\Scripts\python.exe clap_trigger.py --calibrate` and follow the three steps (stay quiet, double-clap a few times, talk normally). The values are saved under that mic's name in `config.json` (`clap.mics`). Mics without their own values use the general `clap` settings.

While the laptop itself is playing something loud (music, a video, Jarvis talking), claps are ignored. Otherwise the drums of *Back in Black* coming out of the speakers can restart the show. The log then says `double clap ignored - speakers playing`. Windows only tells how loud the output is, not where it goes, so this also applies when you wear headphones.

## Work session

While the HUD is still up, JARVIS opens my apps behind it and puts each one on its screen: Spotify on the laptop, Codex on the left monitor, Claude Code on the right one. When the HUD fades out, everything is already in place. Apps that are already open just get moved.

Which apps go where is set in `config.json` under `work_session.apps`:

```json
{"name": "Codex", "exe": "ChatGPT.exe", "launch": ["explorer.exe", "shell:AppsFolder\\OpenAI.Codex_2p2nqsd0c76g0!App"], "monitor": "left", "place": "full"}
```

- `exe` is the process that owns the window (the Codex app runs as `ChatGPT.exe`)
- `launch` is the command that starts it: a program with arguments, a link like `spotify:`, or a Store app via `explorer.exe shell:AppsFolder\<AppID>` (find the AppID with `Get-StartApps` in PowerShell)
- `monitor` is `laptop`, `left`, `right` or a number, `place` is `full`, `left` or `right` (half the screen)
- `title_contains` (optional) picks the right window when an app opens several

`python work_session.py` runs it on its own, without the show.

## Brain (early stage)

Jarvis thinks with Claude, through Claude Code and my normal Claude subscription, so there's no API key and no extra cost. One Claude Code process stays open for the whole conversation, which keeps answers quick after the first one and lets Jarvis remember what we talked about.

```powershell
.venv\Scripts\python.exe brain.py          # type a question, Jarvis answers out loud
.venv\Scripts\python.exe brain.py --mute   # text only
```

`reset` starts a fresh conversation, `exit` quits. Claude's built-in tools (files, shell, web) are switched off. Speech recognition comes later.

### My documents (optional)

Jarvis can answer questions from my own documents through my local MCP server ([Maxi3010/mcp-mk](https://github.com/Maxi3010/mcp-mk), toolset `docs`), which searches the Personal Assistant knowledge base. To switch it on:

1. Set up the MCP server and set the access code once: `setx UNIRAG_TOKEN "..."`. `setx` only affects windows opened afterwards, so start Jarvis from a new PowerShell window.
2. Copy `mcp.example.json` to `mcp.json` (git-ignored) and put in the path to `mcp-server.exe`.
3. Set `brain.mcp.enabled` to `true` in `config.json`.

Only the tools in `brain.mcp.allowed_tools` may run (by default `docs_search` and `docs_list_collections`, no slow `docs_ask`). Claude Code connects the MCP server in the background, so right after a start the first question waits up to `brain.mcp.startup_wait_seconds` (10 s by default). The Personal Assistant app has to be running; if it isn't, Jarvis says so. Passages Jarvis reads go to Claude as part of the conversation.

Needs the Claude Code command line, logged in once: run `claude`, type `/login` and pick your Claude subscription. Settings in `config.json` under `brain` (`model`: `sonnet` or `haiku`).

## Setup (Windows)

Needs Python 3.10+, Google Chrome (Edge works as a fallback) and the Spotify desktop app with Premium.

```powershell
cd C:\Users\<you>\Projects\jarvis
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.venv\Scripts\python.exe boot.py          # test the show once
powershell -ExecutionPolicy Bypass -File scripts\install-autostart.ps1
```

This installs two tasks: the show right after login and the clap listener. Add `-NoClap` if you only want the show. `scripts\uninstall-autostart.ps1` removes both again.

### Spotify (one time)

A `spotify:` link only opens the song page, it doesn't start the song. So JARVIS tells Spotify what to play through the Web API. That's free, it just needs your own little developer app:

1. Go to [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), log in and click **Create app**.
2. Any name and description (e.g. "JARVIS"), Redirect URI exactly `http://127.0.0.1:8888/callback`, tick **Web API**, save.
3. Copy the **Client ID** from the app's settings into `config.json` as `spotify_client_id`.
4. Run `.venv\Scripts\python.exe spotify_api.py --login` and click **Agree** in the browser.
5. Check it with `.venv\Scripts\python.exe spotify_api.py --test`.

No client secret is needed. The login is stored in `.cache\spotify_token.json`. Without it the show still runs, but the music may not start.

Handy flags:

- `python boot.py --no-music` runs the show without Spotify
- `python boot.py --no-session` runs the show without opening the work apps
- `python boot.py --dry-run` only prints the greeting and writes `hud/stats.js`
- Open `hud/index.html` in a browser to preview the HUD with demo data (`?role=side&idx=1` for a side screen)

## Configuration

Everything lives in `config.json`:

| Key | Meaning |
|-----|---------|
| `user_name` | How Jarvis addresses you |
| `city`, `latitude`, `longitude` | Location for the weather (Open-Meteo, no API key) |
| `spotify_track_uri` | Song to play. In Spotify: right-click the song → Share → Copy song link, then turn `https://open.spotify.com/track/<id>` into `spotify:track:<id>` |
| `spotify_client_id` | Client ID of your Spotify developer app (see above) |
| `music_duck_volume` | Spotify volume while Jarvis speaks (0–1) |
| `voice`, `voice_rate`, `voice_pitch` | Microsoft neural voice used for Jarvis |
| `voice_delay_seconds` | When Jarvis starts talking |
| `show_duration_seconds` | How long the HUD stays up |
| `all_monitors` | `false` = main screen only |
| `work_session.enabled` | Open and arrange the work apps after the show |
| `work_session.apps` | Which apps go on which monitor (see Work session) |
| `clap.threshold` | How loud a clap must be (0–1) |
| `clap.sharpness` | How much louder than the background noise a clap must be |
| `clap.min_gap`, `clap.max_gap` | Allowed seconds between the two claps |
| `clap.cooldown` | Seconds before the show can start again |
| `clap.mics` | Own `threshold`/`sharpness` per microphone, written by `--calibrate` |

## How it works

- `boot.py` collects stats with `psutil`, fetches the weather, writes `hud/stats.js` and opens one Chrome window per monitor. All of them share one Chrome process with its own temporary profile, so your normal browser stays untouched. The windows are then pinned borderless and on top of each monitor through the Win32 API.
- The HUD only animates `transform` and `opacity`, which the graphics card handles on its own. The side screens are kept calm on purpose, because monitors on a USB display adapter cost CPU for every pixel that changes.
- Spotify gets a head start while the stats are collected. `spotify_api.py` opens the desktop app, waits until it shows up as a device and tells it to play the song. Then Spotify is minimised so the HUD stays in front.
- The voice is generated with `edge-tts` (British "Ryan" voice) and played with `pygame`. Without internet it falls back to the built-in Windows voice.
- Ducking uses `pycaw` and only changes Spotify's own volume in the Windows mixer.

## Notes

- The voice is a British neural voice in the spirit of the films, not a clone of the actor's voice.
- Iron Man, J.A.R.V.I.S. and Stark Industries belong to Marvel. This is a private fan project.
