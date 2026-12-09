"""
J.A.R.V.I.S. boot show.

Runs right after Windows login:
  1. collects real system stats + the weather
  2. opens the HUD fullscreen on every monitor
  3. starts "Back in Black" on Spotify
  4. Jarvis greets you (music ducks while he talks)
  5. closes the HUD again

Usage:
  python boot.py            # full show
  python boot.py --no-music # without Spotify
  python boot.py --dry-run  # only write hud/stats.js and print the greeting
"""

from __future__ import annotations

import argparse
import asyncio
import ctypes
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HUD_DIR = ROOT / "hud"
CACHE_DIR = ROOT / ".cache"
IS_WINDOWS = sys.platform == "win32"
PROFILE_PREFIX = "jarvis-hud-"
HUD_PROFILE = Path(tempfile.gettempdir()) / f"{PROFILE_PREFIX}shared"  # one profile = one browser process


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def load_config() -> dict:
    with open(ROOT / "config.json", encoding="utf-8") as f:
        return json.load(f)


# --------------------------------------------------------------------------- stats

WEATHER_CODES = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "foggy", 51: "drizzling", 53: "drizzling", 55: "drizzling",
    61: "rainy", 63: "rainy", 65: "pouring", 66: "freezing rain", 67: "freezing rain",
    71: "snowing lightly", 73: "snowing", 75: "snowing heavily", 77: "snowing",
    80: "showery", 81: "showery", 82: "pouring", 85: "snowing", 86: "snowing heavily",
    95: "stormy", 96: "stormy", 99: "stormy",
}


def get_weather(cfg: dict) -> tuple[int | None, str | None]:
    try:
        import requests
        r = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": cfg["latitude"], "longitude": cfg["longitude"],
                    "current": "temperature_2m,weather_code"},
            timeout=4,
        )
        cur = r.json()["current"]
        return round(cur["temperature_2m"]), WEATHER_CODES.get(cur["weather_code"], "changeable")
    except Exception as e:  # offline at boot is normal, the show still runs
        log(f"weather unavailable: {e}")
        return None, None


def get_wifi_name() -> str | None:
    if not IS_WINDOWS:
        return None
    try:
        out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                             text=True, timeout=3, creationflags=0x08000000).stdout
        for line in out.splitlines():
            key, _, val = line.partition(":")
            if key.strip() == "SSID":
                return val.strip() or None
    except Exception:
        pass
    return None


def get_local_ip() -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 80))
            return s.getsockname()[0]
    except Exception:
        return None


def get_monitors() -> list[dict]:
    try:
        from screeninfo import get_monitors as gm
        mons = [{"x": m.x, "y": m.y, "w": m.width, "h": m.height, "primary": bool(m.is_primary)} for m in gm()]
        mons.sort(key=lambda m: (not m["primary"], m["x"]))  # primary first
        return mons or [{"x": 0, "y": 0, "w": 1920, "h": 1080, "primary": True}]
    except Exception:
        return [{"x": 0, "y": 0, "w": 1920, "h": 1080, "primary": True}]


def collect_stats(cfg: dict, monitors: list[dict]) -> dict:
    import platform
    import psutil

    psutil.cpu_percent(None)
    time.sleep(0.4)
    batt = psutil.sensors_battery()
    disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\" if IS_WINDOWS else "/")
    temp, weather = get_weather(cfg)
    os_name = f"{platform.system()} {platform.release()}"
    if IS_WINDOWS and int(platform.version().split(".")[-1] or 0) >= 22000:
        os_name = "Windows 11"

    return {
        "user": cfg["user_name"],
        "host": socket.gethostname(),
        "os": os_name,
        "cpu_cores": psutil.cpu_count(),
        "cpu_percent": round(psutil.cpu_percent(None)),
        "ram_total_gb": round(psutil.virtual_memory().total / 1024**3),
        "ram_percent": round(psutil.virtual_memory().percent),
        "disk_free_gb": round(disk.free / 1024**3),
        "disk_percent": round(disk.percent),
        "battery_percent": round(batt.percent) if batt else None,
        "plugged": bool(batt.power_plugged) if batt else True,
        "wifi": get_wifi_name(),
        "ip_local": get_local_ip(),
        "city": cfg["city"],
        "temp_c": temp,
        "weather": weather,
        "monitors": len(monitors),
        "show_seconds": cfg["show_duration_seconds"],
        "voice_delay": cfg["voice_delay_seconds"],
    }


# --------------------------------------------------------------------------- greeting

def build_greeting(s: dict) -> str:
    h = datetime.now().hour
    name = s["user"]
    if h < 5:
        opener = f"Burning the midnight oil again, {name}?"
    elif h < 12:
        opener = f"Good morning, {name}."
    elif h < 18:
        opener = f"Good afternoon, {name}."
    else:
        opener = f"Good evening, {name}."

    parts = [f"{opener} Welcome home. All systems are online."]
    if s["temp_c"] is not None:
        parts.append(f"It's {s['temp_c']} degrees and {s['weather']} in {s['city']}.")
    if s["battery_percent"] is not None and not s["plugged"] and s["battery_percent"] < 30:
        parts.append(f"Battery is at {s['battery_percent']} percent. I'd suggest finding a charger.")
    elif s["ram_percent"] > 85:
        parts.append("Memory is running rather full, I might close a few things if I were you.")

    parts.append(random.choice([
        "Shall we get to work?",
        "What are we building today?",
        "I've taken the liberty of starting your music.",
        "Try not to break anything before lunch.",
        "Ready when you are.",
    ]))
    return " ".join(parts)


# --------------------------------------------------------------------------- HUD windows

def find_browser(pref: str = "auto") -> str | None:
    candidates = {
        "edge": [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"],
        "chrome": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                   r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                   os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")],
    }
    order = [pref] if pref in candidates else ["chrome", "edge"]
    for name in order:
        for p in candidates[name]:
            if os.path.exists(p):
                return p
    return shutil.which("msedge") or shutil.which("chrome") or shutil.which("chromium")


def set_dpi_aware() -> None:
    """Work in real pixels, otherwise window positions are off on scaled displays."""
    if IS_WINDOWS:
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per-monitor v2
        except Exception:
            pass


def _find_hud_windows() -> dict[int, int]:
    """{monitor index: hwnd} of the HUD windows (the page sets its title to JARVIS-HUD-<idx>)."""
    user32 = ctypes.windll.user32
    found: dict[int, int] = {}

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(hwnd, buf, 64)
            if buf.value.startswith("JARVIS-HUD-"):
                try:
                    found[int(buf.value.split("-")[-1])] = hwnd
                except ValueError:
                    pass
        return True

    user32.EnumWindows(cb, 0)
    return found


def _make_borderless(hwnd: int, m: dict) -> None:
    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
    GWL_STYLE, GWL_EXSTYLE = -16, -20
    frame = 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000  # caption, resize border, sys menu, min, max
    edges = 0x1 | 0x100 | 0x200 | 0x20000                                    # dialog, window, client, static edge
    style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
    user32.SetWindowLongPtrW(hwnd, GWL_STYLE, (style & ~frame) | 0x80000000)  # WS_POPUP
    ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex & ~edges)
    HWND_TOPMOST = ctypes.c_void_p(-1)  # keeps Spotify and friends behind the HUD
    SWP_NOACTIVATE, SWP_FRAMECHANGED, SWP_SHOWWINDOW = 0x10, 0x20, 0x40
    user32.SetWindowPos(hwnd, HWND_TOPMOST, m["x"], m["y"], m["w"], m["h"],
                        SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW)


def place_hud_windows(monitors: list[dict], wanted: range, timeout: float = 10.0) -> bool:
    """Wait for the HUD windows in `wanted`, strip their frame and pin each one fullscreen on its monitor."""
    if not IS_WINDOWS:
        return True
    placed: set[int] = set()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for idx, hwnd in _find_hud_windows().items():
            if idx in wanted and idx not in placed:
                _make_borderless(hwnd, monitors[idx])
                placed.add(idx)
        if placed >= set(wanted):
            return True
        time.sleep(0.1)
    log(f"HUD windows missing: {sorted(set(wanted) - placed)}")
    return False


def open_hud(browser: str, monitors: list[dict]) -> list[subprocess.Popen]:
    """All HUD windows live in ONE browser process (shared profile): the first launch starts it,
    the following launches only hand their window over to it. --kiosk hides Chrome's own title bar
    (it draws that itself, so removing the Win32 frame alone is not enough), but kiosk puts every
    window on the primary monitor, so place_hud_windows moves each one to its screen afterwards."""
    base = [
        browser, "--kiosk", f"--user-data-dir={HUD_PROFILE}", "--force_high_performance_gpu",
        "--no-first-run", "--no-default-browser-check", "--disable-features=Translate",
        "--autoplay-policy=no-user-gesture-required", "--disable-session-crashed-bubble",
        "--hide-crash-restore-bubble", "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
    ]
    procs = []
    for i, m in enumerate(monitors):
        role = "main" if i == 0 else "side"
        url = (HUD_DIR / "index.html").as_uri() + f"?role={role}&idx={i}"
        procs.append(subprocess.Popen(base + [
            f"--app={url}",
            f"--window-position={m['x']},{m['y']}",
            f"--window-size={m['w']},{m['h']}",
        ]))
        log(f"HUD {role} on monitor {i + 1} ({m['w']}x{m['h']} @ {m['x']},{m['y']})")
        if i == 0:  # the main process has to be up before the others can join it
            place_hud_windows(monitors, range(0, 1))
    place_hud_windows(monitors, range(len(monitors)))
    time.sleep(1.0)  # the browser sometimes restores its own bounds right after loading
    place_hud_windows(monitors, range(len(monitors)), timeout=2)
    return procs


def close_hud(procs: list[subprocess.Popen]) -> None:
    """Close only our own HUD windows (identified by their private profile folder)."""
    import psutil
    for p in procs:
        try:
            p.terminate()
        except Exception:
            pass
    for proc in psutil.process_iter(["cmdline"]):
        try:
            if any(PROFILE_PREFIX in part for part in (proc.info["cmdline"] or [])):
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


# --------------------------------------------------------------------------- Spotify

def _windows_of(exe_name: str) -> list[tuple[int, str]]:
    """(hwnd, title) of all visible top-level windows that belong to exe_name."""
    if not IS_WINDOWS:
        return []
    import psutil
    user32 = ctypes.windll.user32
    pids = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == exe_name}
    found: list[tuple[int, str]] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                found.append((hwnd, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return found


def _window_titles_of(exe_name: str) -> list[str]:
    return [t for _, t in _windows_of(exe_name)]


def minimize_spotify() -> None:
    """Spotify pops up when it starts; push it out of the way so the HUD stays in front."""
    SW_MINIMIZE = 6
    for hwnd, _ in _windows_of("spotify.exe"):
        ctypes.windll.user32.ShowWindow(hwnd, SW_MINIMIZE)


def spotify_is_playing() -> bool:
    # Spotify's window title is "Artist - Song" while playing, "Spotify Premium" when paused.
    return any(" - " in t for t in _window_titles_of("spotify.exe"))


def press_media_play_pause() -> None:
    VK_MEDIA_PLAY_PAUSE = 0xB3
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_MEDIA_PLAY_PAUSE, 0, 2, 0)


def start_music(cfg: dict) -> None:
    uri = cfg["spotify_track_uri"]
    if not IS_WINDOWS:
        log(f"(not on Windows) would play {uri}")
        return
    import spotify_api
    client_id = cfg.get("spotify_client_id", "").strip()
    if client_id and spotify_api.is_logged_in():
        t0 = time.monotonic()
        try:
            device = spotify_api.play_track(client_id, uri)
            log(f"music playing on {device} after {time.monotonic() - t0:.1f} s")
            set_spotify_volume(1.0)  # full volume in the Windows mixer too (in case a show was cut off while ducked)
            time.sleep(0.5)
            minimize_spotify()
            return
        except Exception as e:
            log(f"Spotify Web API failed ({e}), falling back to the link")
    else:
        log("Spotify Web API not set up (see README), falling back to the link")
    _start_music_via_link(uri)


def _start_music_via_link(uri: str) -> None:
    # Fallback only: the spotify: link just opens the song page, it does not start the song,
    # and pressing play resumes whatever was queued before. Hence the Web API above.
    log("starting Back in Black via link")
    t0 = time.monotonic()
    os.startfile(uri)
    loaded_at: float | None = None
    pressed = False
    while time.monotonic() - t0 < 20:  # a cold Spotify start can take 10 s and more
        time.sleep(0.5)
        titles = _window_titles_of("spotify.exe")
        if any(" - " in t for t in titles):  # "Artist - Song" = playing
            log(f"music playing after {time.monotonic() - t0:.1f} s")
            break
        if titles and loaded_at is None:
            loaded_at = time.monotonic()
        # Spotify is up but paused: press play once, and only after it had time to load the track
        if loaded_at and not pressed and time.monotonic() - loaded_at > 4:
            log("Spotify is paused, pressing play")
            press_media_play_pause()
            pressed = True
    else:
        log("Spotify did not start playing")
    minimize_spotify()


def set_spotify_volume(level: float) -> bool:
    """Change only Spotify's own volume in the Windows mixer (for ducking under the voice)."""
    try:
        from pycaw.pycaw import AudioUtilities
        hit = False
        for s in AudioUtilities.GetAllSessions():
            if s.Process and s.Process.name().lower() == "spotify.exe":
                s.SimpleAudioVolume.SetMasterVolume(level, None)
                hit = True
        return hit
    except Exception as e:
        log(f"volume ducking unavailable: {e}")
        return False


# --------------------------------------------------------------------------- voice

async def _tts(text: str, cfg: dict, out: Path) -> None:
    import edge_tts
    await edge_tts.Communicate(text, cfg["voice"], rate=cfg["voice_rate"], pitch=cfg["voice_pitch"]).save(str(out))


def synthesize(text: str, cfg: dict) -> Path | None:
    CACHE_DIR.mkdir(exist_ok=True)
    out = CACHE_DIR / "greeting.mp3"
    try:
        asyncio.run(_tts(text, cfg, out))
        return out
    except Exception as e:
        log(f"online voice failed ({e}), falling back to Windows voice")
        return None


def speak(mp3: Path | None, text: str) -> None:
    if mp3 is not None:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(str(mp3))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.quit()
    elif IS_WINDOWS:  # offline fallback: built-in Windows voice
        safe = text.replace("'", "''")
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Add-Type -AssemblyName System.Speech; "
                        f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')"],
                       creationflags=0x08000000)


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-session", action="store_true", help="don't open and arrange the work apps afterwards")
    args = ap.parse_args()

    set_dpi_aware()
    cfg = load_config()
    monitors = get_monitors()
    if not cfg.get("all_monitors", True):
        monitors = monitors[:1]

    # Spotify needs the longest to wake up, so it gets a head start while the stats are collected
    music = cfg.get("music_enabled", True) and not args.no_music and not args.dry_run
    music_thread = threading.Thread(target=start_music, args=(cfg,), daemon=True)
    if music:
        music_thread.start()

    stats = collect_stats(cfg, monitors)
    stats["greeting"] = build_greeting(stats)
    (HUD_DIR / "stats.js").write_text("window.JARVIS_STATS = " + json.dumps(stats, ensure_ascii=False) + ";\n",
                                      encoding="utf-8")
    log(f"greeting: {stats['greeting']}")
    if args.dry_run:
        return

    # prepare the voice in parallel so it is ready when the HUD reaches "ONLINE"
    voice: dict = {}
    tts_thread = threading.Thread(target=lambda: voice.setdefault("mp3", synthesize(stats["greeting"], cfg)))
    tts_thread.start()

    browser = find_browser(cfg.get("browser", "auto"))
    if not browser:
        log("no Edge/Chrome found, cannot show the HUD")
        return
    t0 = time.monotonic()
    procs = open_hud(browser, monitors)

    tts_thread.join(timeout=15)
    time.sleep(max(0.0, cfg["voice_delay_seconds"] - (time.monotonic() - t0)))
    if music and not set_spotify_volume(cfg["music_duck_volume"]):
        log("Spotify is not playing yet, nothing to duck")
    speak(voice.get("mp3"), stats["greeting"])
    if music:
        set_spotify_volume(1.0)

    # Work session: open and arrange the apps now, behind the (topmost) HUD,
    # so everything is in place the moment the HUD fades out.
    session = cfg.get("work_session", {}).get("enabled", False) and not args.no_session
    session_thread = None
    if session:
        import work_session

        def arrange() -> None:
            if music:
                music_thread.join(timeout=15)  # don't let start_music minimise Spotify after we placed it
            work_session.run(cfg, monitors)

        session_thread = threading.Thread(target=arrange, daemon=True)
        session_thread.start()

    time.sleep(max(0.0, cfg["show_duration_seconds"] - (time.monotonic() - t0)))
    if session_thread:
        session_thread.join(timeout=20)
    elif music:
        minimize_spotify()  # Spotify likes to pop back up once it has loaded
    close_hud(procs)
    log("show finished")


if __name__ == "__main__":
    main()
