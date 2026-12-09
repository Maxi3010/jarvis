"""
Spotify Web API helper.

The spotify: link only opens a song page in the desktop app, it never starts the song.
The Web API can tell the desktop app exactly what to play. It is free, but needs a
(free) developer app and a one-time login. Playback control needs Spotify Premium.

Login uses PKCE, so there is no client secret: the client ID alone is not a secret.
The refresh token lands in .cache/spotify_token.json (ignored by git).

Usage:
  python spotify_api.py --login   # one time: opens the browser, you click "Agree"
  python spotify_api.py --test    # plays the song from config.json
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import secrets
import socket
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

ROOT = Path(__file__).resolve().parent
TOKEN_FILE = ROOT / ".cache" / "spotify_token.json"
REDIRECT_URI = "http://127.0.0.1:8888/callback"  # must match the app settings on developer.spotify.com
SCOPES = "user-modify-playback-state user-read-playback-state"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"


class SpotifyError(Exception):
    pass


def load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def is_logged_in() -> bool:
    return TOKEN_FILE.exists()


# --------------------------------------------------------------------------- login

def login(client_id: str) -> None:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    result: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            if url.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            result.update({k: v[0] for k, v in parse_qs(url.query).items()})
            ok = "code" in result and result.get("state") == state
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "JARVIS is connected to Spotify. You can close this tab." if ok \
                else f"Spotify login failed: {result.get('error', 'unknown error')}"
            self.wfile.write(f"<body style='font-family:sans-serif;padding:40px'>{msg}</body>".encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 8888), Callback)
    server.timeout = 1
    webbrowser.open(AUTH_URL + "?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT_URI,
        "scope": SCOPES, "state": state,
        "code_challenge_method": "S256", "code_challenge": challenge,
    }))
    print("Your browser opened the Spotify login. Waiting up to 5 minutes...")
    deadline = time.monotonic() + 300
    while "code" not in result and "error" not in result and time.monotonic() < deadline:
        server.handle_request()
    server.server_close()

    if result.get("state") != state or "code" not in result:
        raise SpotifyError(f"login failed: {result.get('error', 'no answer from the browser')}")

    r = requests.post(TOKEN_URL, data={
        "grant_type": "authorization_code", "code": result["code"], "redirect_uri": REDIRECT_URI,
        "client_id": client_id, "code_verifier": verifier,
    }, timeout=10)
    if r.status_code != 200:
        raise SpotifyError(f"token exchange failed: {r.status_code} {r.text}")
    _save_token(r.json())
    print("Done. JARVIS can now start your music.")


def _save_token(data: dict, old: dict | None = None) -> dict:
    token = {
        "access_token": data["access_token"],
        # Spotify only sometimes hands out a new refresh token, otherwise the old one stays valid
        "refresh_token": data.get("refresh_token") or (old or {}).get("refresh_token"),
        "expires_at": time.time() + data.get("expires_in", 3600),
    }
    TOKEN_FILE.parent.mkdir(exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(token), encoding="utf-8")
    return token


def access_token(client_id: str) -> str:
    if not TOKEN_FILE.exists():
        raise SpotifyError("not logged in, run: python spotify_api.py --login")
    token = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    if token["expires_at"] - 60 > time.time():
        return token["access_token"]
    r = requests.post(TOKEN_URL, data={
        "grant_type": "refresh_token", "refresh_token": token["refresh_token"], "client_id": client_id,
    }, timeout=10)
    if r.status_code != 200:
        raise SpotifyError(f"token refresh failed: {r.status_code} {r.text}")
    return _save_token(r.json(), token)["access_token"]


# --------------------------------------------------------------------------- playback

def _pick_device(devices: list[dict]) -> dict | None:
    """Prefer the Spotify app on this laptop over phones, speakers, etc."""
    host = socket.gethostname().lower()
    computers = [d for d in devices if d.get("type") == "Computer"]
    for d in computers:
        if d.get("name", "").lower() == host:
            return d
    return computers[0] if computers else None


def wait_for_device(token: str, timeout: float) -> dict | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = requests.get(f"{API}/me/player/devices", headers={"Authorization": f"Bearer {token}"}, timeout=5)
        if r.status_code == 200:
            device = _pick_device(r.json().get("devices", []))
            if device:
                return device
        time.sleep(0.5)
    return None


def play_track(client_id: str, uri: str, timeout: float = 25) -> str:
    """Start the Spotify desktop app (if needed) and play exactly this track on it.
    Returns the device name. Raises SpotifyError if it does not work out."""
    token = access_token(client_id)
    os.startfile("spotify:")  # opens (or wakes) the desktop app, so it shows up as a device
    t0 = time.monotonic()
    device = wait_for_device(token, timeout)
    if not device:
        raise SpotifyError("the Spotify app did not show up as a device")
    auth = {"Authorization": f"Bearer {token}"}

    def send_play() -> None:
        # right after start the device sometimes still refuses commands, so retry briefly
        while True:
            r = requests.put(f"{API}/me/player/play", params={"device_id": device["id"]},
                             headers=auth, json={"uris": [uri]}, timeout=5)
            if r.status_code in (200, 202, 204):
                return
            if time.monotonic() - t0 > timeout:
                raise SpotifyError(f"play failed: {r.status_code} {r.text}")
            time.sleep(0.7)

    send_play()
    # On a cold start the app finishes loading after our command and restores its old paused
    # state. So watch for a few seconds and send play again until the song really runs.
    steady = 0
    watch_until = time.monotonic() + 10
    while time.monotonic() < watch_until and steady < 3:
        time.sleep(1)
        r = requests.get(f"{API}/me/player", headers=auth, timeout=5)
        state = r.json() if r.status_code == 200 and r.content else {}
        if state.get("is_playing") and (state.get("item") or {}).get("uri") == uri:
            steady += 1
        else:
            steady = 0
            send_play()
    set_volume(token, device["id"], 100)
    return device["name"]


def set_volume(token: str, device_id: str, percent: int) -> None:
    """Spotify's own volume slider (the Windows mixer is handled separately in boot.py)."""
    r = requests.put(f"{API}/me/player/volume", params={"volume_percent": percent, "device_id": device_id},
                     headers={"Authorization": f"Bearer {token}"}, timeout=5)
    if r.status_code not in (200, 202, 204):
        raise SpotifyError(f"volume failed: {r.status_code} {r.text}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    client_id = cfg.get("spotify_client_id", "").strip()
    if not client_id:
        raise SystemExit("Put your app's Client ID into config.json (spotify_client_id) first.")
    if args.login:
        login(client_id)
    if args.test:
        print(f"playing on: {play_track(client_id, cfg['spotify_track_uri'])}")
    if not (args.login or args.test):
        ap.print_help()


if __name__ == "__main__":
    main()
