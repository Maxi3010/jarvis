"""
Work session: opens my apps and puts each one on its monitor.

boot.py starts this while the HUD is still up (the HUD is topmost, so nothing
shows through) and when the HUD fades out, everything is already in place.
The apps and where they go live in config.json under "work_session".

Monitor names:  "laptop" = primary screen, "left" / "right" = the outer
external screens (sorted by position), or a number (0 = primary, then by position).
Placement:      "full" (maximised), "left" / "right" (half of the screen).

Usage:
  python work_session.py   # run it on its own, without the show
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
user32 = ctypes.windll.user32 if sys.platform == "win32" else None

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x80
GW_OWNER = 4
SW_RESTORE, SW_MAXIMIZE = 9, 3
SWP_NOZORDER, SWP_NOACTIVATE = 0x4, 0x10
DWMWA_EXTENDED_FRAME_BOUNDS = 9


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# --------------------------------------------------------------------------- windows

def main_windows(exe: str) -> list[int]:
    """Visible, titled, top-level app windows of exe (no tool windows, no dialogs), biggest first."""
    import psutil
    pids = {p.pid for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == exe.lower()}
    found: list[tuple[int, int]] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in pids or not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
            return True
        if user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        if buf.value.startswith("JARVIS-HUD-"):  # never move the HUD itself
            return True
        r = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        found.append((hwnd, (r.right - r.left) * (r.bottom - r.top)))
        return True

    user32.EnumWindows(cb, 0)
    # a minimised window reports a tiny rect, so it still loses against normal ones; fine as a tie-breaker
    return [h for h, _ in sorted(found, key=lambda x: -x[1])]


def work_area(mon: dict) -> tuple[int, int, int, int]:
    """Monitor rect without the taskbar."""
    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

    user32.MonitorFromPoint.restype = ctypes.c_void_p
    pt = wt.POINT(mon["x"] + mon["w"] // 2, mon["y"] + mon["h"] // 2)
    hmon = user32.MonitorFromPoint(pt, 2)  # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    user32.GetMonitorInfoW(ctypes.c_void_p(hmon), ctypes.byref(mi))
    w = mi.rcWork
    return w.left, w.top, w.right, w.bottom


def place(hwnd: int, area: tuple[int, int, int, int], how: str) -> None:
    user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
    left, top, right, bottom = area
    if how == "left":
        right = left + (right - left) // 2
    elif how == "right":
        left = left + (right - left) // 2

    user32.ShowWindow(ctypes.c_void_p(hwnd), SW_RESTORE)  # a maximised/minimised window ignores moves
    user32.SetWindowPos(hwnd, None, left, top, right - left, bottom - top, SWP_NOZORDER | SWP_NOACTIVATE)
    if how == "full":
        user32.ShowWindow(ctypes.c_void_p(hwnd), SW_MAXIMIZE)  # maximises on the monitor it now sits on
        return

    # Windows 10/11 windows have an invisible resize border of a few pixels: grow by it so halves meet exactly
    outer, frame = wt.RECT(), wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(outer))
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(hwnd), DWMWA_EXTENDED_FRAME_BOUNDS,
                                                   ctypes.byref(frame), ctypes.sizeof(frame)) == 0:
        dl, dt = frame.left - outer.left, frame.top - outer.top
        dr, db = outer.right - frame.right, outer.bottom - frame.bottom
        user32.SetWindowPos(hwnd, None, left - dl, top - dt, right - left + dl + dr, bottom - top + dt + db,
                            SWP_NOZORDER | SWP_NOACTIVATE)


# --------------------------------------------------------------------------- monitors

def resolve_monitor(name, monitors: list[dict]) -> dict:
    """monitors as boot.get_monitors() returns them: primary first."""
    primary = monitors[0]
    by_x = sorted(monitors, key=lambda m: m["x"])
    externals = [m for m in by_x if m is not primary] or [primary]
    if isinstance(name, int):
        return by_x[name] if 0 <= name < len(by_x) else primary
    return {"laptop": primary, "left": externals[0], "right": externals[-1]}.get(str(name).lower(), primary)


# --------------------------------------------------------------------------- run

def _launch(cmd: list[str]) -> None:
    cmd = [os.path.expandvars(c) for c in cmd]
    if len(cmd) == 1 and ":" in cmd[0] and not Path(cmd[0]).exists():  # a link like spotify:
        os.startfile(cmd[0])
    else:
        subprocess.Popen(cmd, creationflags=0x08000000)  # no console window


def run(cfg: dict, monitors: list[dict], timeout: float = 25) -> None:
    apps = cfg.get("work_session", {}).get("apps", [])
    if not apps:
        return
    t0 = time.monotonic()
    pending = []
    for app in apps:
        before = set(main_windows(app["exe"]))
        if app.get("launch"):
            try:
                _launch(app["launch"])
            except Exception as e:
                log(f"{app['name']}: could not start ({e})")
                continue
        # an app that already has a window may just reuse it (VS Code with the same folder, Spotify, ...),
        # so for those don't wait long for a new one
        pending.append({**app, "before": before, "patience": 5 if before else timeout})

    while pending and time.monotonic() - t0 < timeout:
        for app in list(pending):
            wins = main_windows(app["exe"])
            title = app.get("title_contains", "").lower()
            if title:
                # e.g. VS Code: on a cold start it restores an empty window AND opens the project,
                # and the project's name only shows up in the title once it has loaded
                wins = [h for h in wins if title in _title(h).lower()]
            new = [h for h in wins if h not in app["before"]]
            if new:
                hwnd = new[0]
            elif time.monotonic() - t0 > app["patience"] and wins:
                hwnd = wins[0]
            else:
                continue
            mon = resolve_monitor(app.get("monitor", "laptop"), monitors)
            place(hwnd, work_area(mon), app.get("place", "full"))
            log(f"{app['name']} placed on {app.get('monitor', 'laptop')} ({app.get('place', 'full')})")
            pending.remove(app)
        time.sleep(0.3)
    for app in pending:
        log(f"{app['name']}: no window showed up")


def _title(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def main() -> None:
    import boot
    boot.set_dpi_aware()
    run(boot.load_config(), boot.get_monitors())


if __name__ == "__main__":
    main()
