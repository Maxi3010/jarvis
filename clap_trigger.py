"""
Double-clap listener.

Runs quietly in the background, listens to the microphone and starts the
J.A.R.V.I.S. boot show when you clap twice. Nothing is recorded or saved:
the script only looks at how loud each 20 ms slice of audio is.

It always listens on the current Windows default microphone and switches over
when that changes (headset plugged in, Bluetooth connects, ...). Every mic can
have its own clap settings in config.json, written by --calibrate.

Usage:
  python clap_trigger.py              # listen and trigger the show
  python clap_trigger.py --calibrate  # measure the current mic and save its settings
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import sounddevice as sd

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / ".cache" / "clap.log"
SAMPLE_RATE = 16000
BLOCK = 320          # 20 ms
MIC_CHECK_EVERY = 3  # seconds between "is it still the same default mic?" checks
SPEAKER_LOUD = 0.1   # speaker output peak (0..1) that counts as "something is playing"
SPEAKER_HOLD = 1.0   # ignore claps this many seconds after the speakers were loud

DEFAULTS = {
    "threshold": 0.25,      # peak level a clap must reach (0..1)
    "sharpness": 6.0,       # clap peak vs. background noise
    "min_gap": 0.15,        # seconds between the two claps
    "max_gap": 0.8,
    "cooldown": 30,         # seconds before the next show can start
}


def log(msg: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)  # no-op under pythonw, hence the file as well
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
            LOG_FILE.unlink()
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def read_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def config_mtime() -> float:
    try:
        return (ROOT / "config.json").stat().st_mtime
    except OSError:
        return 0.0


def settings_for(mic: str) -> dict:
    """Default clap settings, overridden by the general clap section, overridden by this mic's own values."""
    clap = read_config().get("clap", {})
    s = dict(DEFAULTS)
    s.update({k: v for k, v in clap.items() if k != "mics"})
    s.update(clap.get("mics", {}).get(mic, {}))
    return s


# --------------------------------------------------------------------------- microphone

def default_mic() -> tuple[str, str] | None:
    """(id, name) of the current Windows default microphone, None if there is none."""
    if sys.platform != "win32":
        try:
            return "default", sd.query_devices(kind="input")["name"]
        except Exception:
            return None
    try:
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import EDataFlow, ERole
        dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(
            EDataFlow.eCapture.value, ERole.eConsole.value)
        return dev.GetId(), AudioUtilities.CreateDevice(dev).FriendlyName
    except Exception:
        return None


def refresh_audio() -> None:
    """PortAudio only reads the device list (and the default mic) once, so restart it."""
    sd._terminate()
    sd._initialize()


class SpeakerMeter:
    """Peak level the default speakers are playing right now (0..1), read from Windows.

    Music or Jarvis' voice coming out of the laptop can sound like claps to the
    mic, so claps are ignored while something loud is playing.
    """

    def __init__(self) -> None:
        self.dev_id: str | None = None
        self.meter = None
        self.refresh()

    def refresh(self) -> None:
        """Follow the Windows default output device; cheap when it hasn't changed."""
        if sys.platform != "win32":
            return
        try:
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
            from pycaw.constants import EDataFlow, ERole
            dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(
                EDataFlow.eRender.value, ERole.eConsole.value)
            dev_id = dev.GetId()
            if dev_id != self.dev_id:
                self.meter = dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None)                     .QueryInterface(IAudioMeterInformation)
                self.dev_id = dev_id
        except Exception:
            self.dev_id, self.meter = None, None

    def peak(self) -> float:
        if self.meter is None:
            return 0.0
        try:
            return float(self.meter.GetPeakValue())
        except Exception:
            self.dev_id, self.meter = None, None
            return 0.0


def open_stream() -> sd.InputStream:
    return sd.InputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK, channels=1, dtype="float32")


# --------------------------------------------------------------------------- detection

class ClapDetector:
    def __init__(self, s: dict):
        self.s = s
        self.noise = deque(maxlen=50)  # last second of background levels
        self.last_clap = 0.0
        self.claps: list[float] = []

    def feed(self, block: np.ndarray, now: float) -> bool:
        """Returns True when a double clap was detected."""
        peak = float(np.max(np.abs(block)))
        rms = float(np.sqrt(np.mean(block ** 2)))
        # median, not mean: a loud first clap must not lift the "background" so much
        # that the (often quieter) second clap no longer stands out
        background = float(np.median(self.noise)) if self.noise else rms
        self.noise.append(rms)

        is_clap = (
            peak >= self.s["threshold"]
            and peak >= background * self.s["sharpness"]
            and now - self.last_clap > 0.1  # one clap spans a few blocks
        )
        if not is_clap:
            return False

        self.last_clap = now
        self.claps = [t for t in self.claps if now - t <= self.s["max_gap"]] + [now]
        if len(self.claps) >= 2 and self.s["min_gap"] <= self.claps[-1] - self.claps[-2] <= self.s["max_gap"]:
            self.claps.clear()
            return True
        return False


def run_show() -> subprocess.Popen:
    # pythonw has no console window; fall back to the current interpreter
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return subprocess.Popen([str(pyw if pyw.exists() else exe), str(ROOT / "boot.py")], cwd=ROOT)


def listen() -> None:
    show: subprocess.Popen | None = None
    last_show = -1e9
    waiting_logged = False

    while True:
        mic = default_mic()
        if mic is None:
            if not waiting_logged:
                log("no microphone connected, waiting")
                waiting_logged = True
            time.sleep(MIC_CHECK_EVERY)
            continue
        waiting_logged = False

        loaded_at = config_mtime()
        s = settings_for(mic[1])
        det = ClapDetector(s)
        speakers = SpeakerMeter()
        speakers_loud_at = -1e9
        try:
            refresh_audio()
            with open_stream() as stream:
                log(f"listening on {mic[1]} (threshold {s['threshold']}, sharpness {s['sharpness']})")
                next_check = time.monotonic() + MIC_CHECK_EVERY
                while True:
                    block, _ = stream.read(BLOCK)
                    now = time.monotonic()
                    if speakers.peak() >= SPEAKER_LOUD:
                        speakers_loud_at = now
                    if now >= next_check:
                        next_check = now + MIC_CHECK_EVERY
                        speakers.refresh()
                        current = default_mic()
                        if current != mic:
                            log(f"default microphone changed to {current[1] if current else 'none'}")
                            break
                        if config_mtime() != loaded_at:  # e.g. a fresh --calibrate
                            log("config.json changed, reloading the clap settings")
                            break
                    if not det.feed(block[:, 0], now):
                        continue
                    running = show is not None and show.poll() is None
                    if running or now - last_show < s["cooldown"]:
                        continue
                    if now - speakers_loud_at < SPEAKER_HOLD:
                        log("double clap ignored - speakers playing")
                        continue
                    log("double clap - starting the show")
                    show = run_show()
                    last_show = now
        except sd.PortAudioError as e:  # mic unplugged mid-stream, driver hiccup, ...
            log(f"microphone error ({e}), retrying")
            time.sleep(MIC_CHECK_EVERY)


# --------------------------------------------------------------------------- calibration

PHASES = [  # (seconds, what to do)
    (5, "Stay quiet."),
    (15, "Now double-clap a few times, like you would to start the show."),
    (10, "Now talk or type normally. This must NOT trigger."),
]


def _events(rows: list[tuple[float, float, float]], min_peak: float) -> list[tuple[float, float, float]]:
    """Merge loud blocks closer than 0.1 s into one event: (time, peak, sharpness)."""
    ev: list[tuple[float, float, float]] = []
    for t, peak, sharp in rows:
        if peak < min_peak:
            continue
        if ev and t - ev[-1][0] < 0.1:
            ev[-1] = (ev[-1][0], max(ev[-1][1], peak), max(ev[-1][2], sharp))
        else:
            ev.append((t, peak, sharp))
    return ev


def calibrate() -> None:
    mic = default_mic()
    if mic is None:
        sys.exit("No microphone connected.")
    name = mic[1]
    print(f"Calibrating: {name}\n")

    refresh_audio()
    blocks: list[tuple[int, float, np.ndarray]] = []  # (phase, time, block)
    with open_stream() as stream:
        t0 = time.monotonic()
        for i, (secs, what) in enumerate(PHASES):
            print(f"[{i + 1}/{len(PHASES)}] {what} ({secs} s)", flush=True)
            end = time.monotonic() + secs
            while time.monotonic() < end:
                block, _ = stream.read(BLOCK)
                blocks.append((i, time.monotonic() - t0, block[:, 0].copy()))

    # peak and "sharpness" (peak vs. the last second's median level) per block
    noise: deque[float] = deque(maxlen=50)
    rows: dict[int, list[tuple[float, float, float]]] = {0: [], 1: [], 2: []}
    for phase, t, b in blocks:
        peak = float(np.max(np.abs(b)))
        rms = float(np.sqrt(np.mean(b ** 2)))
        bg = float(np.median(noise)) if noise else rms
        noise.append(rms)
        rows[phase].append((t, peak, peak / max(bg, 1e-6)))

    other_max = max(p for phase in (0, 2) for _, p, _ in rows[phase])
    claps = _events(rows[1], min_peak=max(other_max * 1.5, 0.01))
    print(f"\nLoudest non-clap sound: {other_max:.3f}")
    print(f"Claps heard: {len(claps)}, peaks {[round(p, 3) for _, p, _ in claps]}")

    if len(claps) < 2:
        sys.exit("Too few claps stood out from the background. Is this the right mic, and is it turned up? Nothing saved.")

    clap_peaks = np.array([p for _, p, _ in claps])
    clap_sharp = np.array([s for _, _, s in claps])
    low = other_max * 1.3                              # comfortably above talking/typing
    high = float(np.percentile(clap_peaks, 20)) * 0.6  # comfortably below most claps
    if high <= low:
        print("Warning: your claps are barely louder than talking on this mic. "
              "Erring on the side of fewer false starts.")
        threshold = low
    else:
        threshold = (low * high) ** 0.5
    sharpness = float(np.clip(np.median(clap_sharp) * 0.5, 3.0, DEFAULTS["sharpness"]))
    new = {"threshold": round(threshold, 4), "sharpness": round(sharpness, 1)}

    # replay the recording with the new values as a quick sanity check
    s = settings_for(name)
    s.update(new)
    det = ClapDetector(s)
    hits = {0: 0, 1: 0, 2: 0}
    for phase, t, b in blocks:
        if det.feed(b, t):
            hits[phase] += 1
    print(f"New settings: {new}")
    print(f"Replay: {hits[1]} double claps while clapping, {hits[0] + hits[2]} false starts otherwise")

    cfg = read_config()
    cfg.setdefault("clap", {}).setdefault("mics", {})[name] = new
    (ROOT / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f'Saved under clap.mics["{name}"] in config.json.')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true")
    args = ap.parse_args()
    try:
        calibrate() if args.calibrate else listen()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
