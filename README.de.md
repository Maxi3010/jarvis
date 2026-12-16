# J.A.R.V.I.S. Boot-Show

[English](README.md)

Mein Laptop startet wie Tony Starks Werkstatt. Nach dem Windows-Login fährt auf allen Bildschirmen ein Arc Reactor hoch, eine Boot-Sequenz läuft mit echten Systemdaten durch, *Back in Black* startet auf Spotify, und Jarvis begrüßt mich.

Das ist Phase 1 eines größeren Projekts. Als Nächstes kommen ein Tagesbriefing aus dem Kalender und danach ein echter Sprachassistent.

## Was beim Login passiert

| Zeit | Was du siehst / hörst |
|------|-----------------------|
| 0 s | HUD blendet auf jedem Monitor im Vollbild ein, der Reactor lädt |
| 0–8 s | Boot-Log mit echten Werten (CPU, RAM, Akku, WLAN, Wetter), die Anzeigen füllen sich |
| ~1 s | *Back in Black* startet auf Spotify |
| ~8 s | „J.A.R.V.I.S. – SYSTEMS ONLINE“ |
| ~9,5 s | Jarvis begrüßt dich mit Namen, die Musik wird dabei leiser |
| 24 s | HUD blendet aus, der Desktop gehört dir |

Die Nebenbildschirme zeigen ein Radar, einen Live-Wert und durchlaufende Datenströme.

## Doppelklatschen

Außer beim Login startet die Show auch, wenn du zweimal klatschst. `clap_trigger.py` läuft im Hintergrund und schaut nur, wie laut das Mikrofon in jedem 20-ms-Abschnitt ist. Es wird nichts aufgenommen oder gespeichert.

Es hört immer auf das aktuelle Windows-Standardmikro und wechselt von selbst, wenn du ein Headset einsteckst oder sich ein Bluetooth-Mikro verbindet. Ist gar kein Mikro da, wartet es einfach. Was es tut, steht in `.cache\clap.log`.

Jedes Mikro hört Klatscher unterschiedlich laut, deshalb jedes, das du nutzt, einmal kalibrieren: als Standardmikro setzen, `.venv\Scripts\python.exe clap_trigger.py --calibrate` starten und die drei Schritte mitmachen (still sein, ein paar Mal doppelt klatschen, normal reden). Die Werte landen unter dem Namen des Mikros in `config.json` (`clap.mics`). Mikros ohne eigene Werte nehmen die allgemeinen `clap`-Einstellungen.

Solange der Laptop selbst etwas laut abspielt (Musik, ein Video, Jarvis' Stimme), werden Klatscher ignoriert. Sonst kann das Schlagzeug von *Back in Black* aus den Lautsprechern die Show neu starten. Im Log steht dann `double clap ignored - speakers playing`. Windows verrät nur, wie laut der Ton rausgeht, nicht wohin, deshalb gilt das auch mit Kopfhörern.

## Arbeits-Session

Während das HUD noch läuft, öffnet JARVIS dahinter meine Apps und schiebt jede auf ihren Bildschirm: Spotify auf den Laptop, Codex auf den linken Monitor, Claude Code auf den rechten. Wenn das HUD ausblendet, steht schon alles. Apps, die schon offen sind, werden nur verschoben.

Welche App wohin kommt, steht in `config.json` unter `work_session.apps`:

```json
{"name": "Codex", "exe": "ChatGPT.exe", "launch": ["explorer.exe", "shell:AppsFolder\\OpenAI.Codex_2p2nqsd0c76g0!App"], "monitor": "left", "place": "full"}
```

- `exe` ist der Prozess, dem das Fenster gehört (die Codex-App läuft als `ChatGPT.exe`)
- `launch` ist der Befehl zum Starten: ein Programm mit Argumenten, ein Link wie `spotify:` oder eine Store-App über `explorer.exe shell:AppsFolder\<AppID>` (die AppID zeigt `Get-StartApps` in PowerShell)
- `monitor` ist `laptop`, `left`, `right` oder eine Zahl, `place` ist `full`, `left` oder `right` (halber Bildschirm)
- `title_contains` (optional) wählt das richtige Fenster, wenn eine App mehrere öffnet

`python work_session.py` startet sie allein, ohne Show.

## Gehirn (frühe Phase)

Jarvis denkt mit Claude, über Claude Code und mein normales Claude-Abo. Es braucht also keinen API-Key und kostet nichts extra. Ein Claude-Code-Prozess bleibt das ganze Gespräch über offen. Dadurch kommen die Antworten nach der ersten schnell, und Jarvis weiß noch, worüber wir geredet haben.

```powershell
.venv\Scripts\python.exe brain.py          # Frage tippen, Jarvis antwortet laut
.venv\Scripts\python.exe brain.py --mute   # nur Text
```

`reset` startet ein neues Gespräch, `exit` beendet. Die eingebauten Werkzeuge von Claude (Dateien, Shell, Web) sind ausgeschaltet. Spracherkennung kommt später.

### Meine Unterlagen (optional)

Jarvis kann Fragen aus meinen eigenen Unterlagen beantworten, über meinen lokalen MCP-Server ([Maxi3010/mcp-mk](https://github.com/Maxi3010/mcp-mk), Toolset `docs`), der die Wissensbasis des Personal Assistant durchsucht. Einschalten:

1. MCP-Server einrichten und den Zugangscode einmal setzen: `setx UNIRAG_TOKEN "..."`. `setx` wirkt erst in neu geöffneten Fenstern, Jarvis also aus einem neuen PowerShell-Fenster starten.
2. `mcp.example.json` nach `mcp.json` kopieren (wird von git ignoriert) und den Pfad zu `mcp-server.exe` eintragen.
3. In `config.json` `brain.mcp.enabled` auf `true` setzen.

Nur die Tools in `brain.mcp.allowed_tools` dürfen laufen (standardmäßig `docs_search` und `docs_list_collections`, nicht das langsame `docs_ask`). Claude Code verbindet den MCP-Server im Hintergrund, deshalb wartet die erste Frage direkt nach dem Start bis zu `brain.mcp.startup_wait_seconds` (standardmäßig 10 s). Die Personal-Assistant-App muss laufen, sonst sagt Jarvis das. Passagen, die Jarvis liest, gehen als Teil des Gesprächs an Claude.

Braucht die Claude-Code-Kommandozeile, einmal angemeldet: `claude` starten, `/login` eingeben und das Claude-Abo wählen. Einstellungen in `config.json` unter `brain` (`model`: `sonnet` oder `haiku`).

## Einrichtung (Windows)

Braucht Python 3.10+, Google Chrome (Edge geht als Notlösung) und die Spotify-Desktop-App mit Premium.

```powershell
cd C:\Users\<du>\Projects\jarvis
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
.venv\Scripts\python.exe boot.py          # Show einmal testen
powershell -ExecutionPolicy Bypass -File scripts\install-autostart.ps1
```

Das legt zwei Aufgaben an: die Show direkt nach dem Login und den Klatsch-Listener. Mit `-NoClap` gibt's nur die Show. `scripts\uninstall-autostart.ps1` entfernt beides wieder.

### Spotify (einmalig)

Ein `spotify:`-Link öffnet nur die Song-Seite, abspielen tut er nichts. Deshalb sagt JARVIS Spotify über die Web API, was laufen soll. Das ist kostenlos, braucht aber eine eigene kleine Entwickler-App:

1. Auf [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) einloggen und **Create app** klicken.
2. Name und Beschreibung egal (z. B. „JARVIS“), Redirect URI genau `http://127.0.0.1:8888/callback`, **Web API** anhaken, speichern.
3. Die **Client ID** aus den App-Einstellungen in `config.json` bei `spotify_client_id` eintragen.
4. `.venv\Scripts\python.exe spotify_api.py --login` ausführen und im Browser auf **Agree** klicken.
5. Mit `.venv\Scripts\python.exe spotify_api.py --test` prüfen.

Ein Client Secret braucht es nicht. Der Login liegt in `.cache\spotify_token.json`. Ohne ihn läuft die Show trotzdem, nur startet die Musik eventuell nicht.

Nützliche Optionen:

- `python boot.py --no-music` – Show ohne Spotify
- `python boot.py --no-session` – Show, ohne die Arbeits-Apps zu öffnen
- `python boot.py --dry-run` – gibt nur die Begrüßung aus und schreibt `hud/stats.js`
- `hud/index.html` im Browser öffnen zeigt das HUD mit Demo-Daten (`?role=side&idx=1` für einen Nebenbildschirm)

## Einstellungen

Alles steht in `config.json`:

| Schlüssel | Bedeutung |
|-----------|-----------|
| `user_name` | Wie Jarvis dich anspricht |
| `city`, `latitude`, `longitude` | Ort fürs Wetter (Open-Meteo, kein API-Key nötig) |
| `spotify_track_uri` | Welcher Song läuft. In Spotify: Rechtsklick auf den Song → Teilen → Songlink kopieren, dann aus `https://open.spotify.com/track/<id>` ein `spotify:track:<id>` machen |
| `spotify_client_id` | Client ID deiner Spotify-Entwickler-App (siehe oben) |
| `music_duck_volume` | Spotify-Lautstärke, während Jarvis spricht (0–1) |
| `voice`, `voice_rate`, `voice_pitch` | Microsoft-Stimme für Jarvis |
| `voice_delay_seconds` | Wann Jarvis zu sprechen beginnt |
| `show_duration_seconds` | Wie lange das HUD bleibt |
| `all_monitors` | `false` = nur Hauptbildschirm |
| `work_session.enabled` | Nach der Show die Arbeits-Apps öffnen und verteilen |
| `work_session.apps` | Welche App auf welchen Monitor kommt (siehe Arbeits-Session) |
| `clap.threshold` | Wie laut ein Klatscher sein muss (0–1) |
| `clap.sharpness` | Wie viel lauter als das Hintergrundgeräusch ein Klatscher sein muss |
| `clap.min_gap`, `clap.max_gap` | Erlaubte Sekunden zwischen den zwei Klatschern |
| `clap.cooldown` | Sekunden, bevor die Show wieder starten kann |
| `clap.mics` | Eigene `threshold`/`sharpness` pro Mikrofon, geschrieben von `--calibrate` |

## Wie es funktioniert

- `boot.py` sammelt Systemwerte mit `psutil`, holt das Wetter, schreibt `hud/stats.js` und öffnet pro Monitor ein Chrome-Fenster. Alle teilen sich einen Chrome-Prozess mit eigenem temporären Profil, dein normaler Browser bleibt also unberührt. Über die Win32-API werden die Fenster dann randlos und im Vordergrund auf ihren Monitor gesetzt.
- Das HUD animiert nur `transform` und `opacity`, das erledigt die Grafikkarte allein. Die Nebenbildschirme sind absichtlich ruhig gehalten, weil Monitore an einem USB-Grafikadapter für jedes geänderte Pixel CPU kosten.
- Spotify startet schon, während die Systemwerte gesammelt werden. `spotify_api.py` öffnet die Desktop-App, wartet, bis sie als Gerät auftaucht, und sagt ihr, welcher Song laufen soll. Danach wird Spotify minimiert, damit das HUD vorne bleibt.
- Die Stimme kommt von `edge-tts` (britische Stimme „Ryan“) und wird mit `pygame` abgespielt. Ohne Internet springt die eingebaute Windows-Stimme ein.
- Das Leiserdrehen läuft über `pycaw` und ändert nur die Spotify-Lautstärke im Windows-Mixer.

## Hinweise

- Die Stimme ist eine britische Neural-Stimme im Stil der Filme, kein Klon der Schauspieler-Stimme.
- Iron Man, J.A.R.V.I.S. und Stark Industries gehören Marvel. Das hier ist ein privates Fanprojekt.
