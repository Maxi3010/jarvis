# Clap trigger

## What it does
Double-clap listener (sounddevice + numpy, no recording) that starts `boot.py`.

## How it works
- Follows the Windows default mic (I switch between mics depending on what's connected), checks every 3 s and reopens the stream; waits if there is no mic.
- Logs to `.cache/clap.log`.
- `--calibrate` measures the current mic (quiet / clap / talk) and saves `threshold`+`sharpness` under its name in `config.json` → `clap.mics`.
- Background level = median of the last second (a loud first clap must not hide a quieter second one).
- Claps are ignored while the default speakers play ≥ 0.1 peak in the last 1 s (pycaw IAudioMeterInformation). Music from the laptop speakers falsely restarted the show.

## Gotchas
- `--calibrate` rewrites `config.json` with indent 2.
- The second clap often arrives much quieter than the first.
- Laptop mic: machine-specific notes are kept locally.
- Open issue: after one reboot the listener task ended with 0xC000013A without logging.

## Last updated
Split out of the old CLAUDE.md when moving to the docs structure (2026-12-15).
