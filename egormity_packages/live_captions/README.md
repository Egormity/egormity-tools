# Live Captions 0.1.0

Local captions for computer playback on Ubuntu, independent of Handy dictation.

- **Super+Alt+C** or the **Live Captions** application toggles capture and the overlay.
- The **×** button or **Escape** closes captions and releases the GPU.
- Drag the title to move the window. Choose Japanese, English, Russian, or automatic language detection in its menu.
- Whisper large-v3-turbo runs locally on NVIDIA CUDA with INT8/FP16 inference.
- PipeWire captures and mixes the monitors of physical output devices, including newly connected devices. It does not capture microphones or change input/output defaults. If there are no physical sinks, it monitors the available virtual sinks.
- The overlay uses XWayland and an above-window hint to avoid Chrome's native-Wayland caption stacking issue.
- Captions and captured audio are not saved. Runtime diagnostics are in the user service journal.

## Install or restore

Requires Ubuntu with Python GI/GTK 3, PipeWire command-line tools, XWayland, an NVIDIA driver, and `uv`.

```sh
python3 egormity_packages/live_captions/install.py
```

The installer creates a Python 3.12 environment and downloads the model under `~/.local/share/live-captions/`. Python dependencies are pinned in `requirements.txt`. GPU libraries are confined to this environment; the system CUDA installation is not changed.

Preferences: `~/.config/live-captions/config.json`. The installer preserves existing preferences and other keyboard shortcuts. Handy's settings and shortcuts are not modified.

```sh
live-captions on
live-captions off
live-captions status
journalctl --user -u live-captions.service
```

The service starts only when toggled on. It is not enabled at login. Loading and warming the model takes a few seconds before capture begins. Speech recognition updates partial utterances roughly every 1.4 seconds, finishes on a pause, and bounds long utterances to eight seconds. End-to-end delay depends on the model and GPU workload; overlapping speakers may reduce accuracy.

## Verification

```sh
~/.local/share/live-captions/venv/bin/python -m unittest discover -s egormity_packages/live_captions/tests
```

For a controlled file test, launch `worker.py --file AUDIO` with `config.worker_environment()` so the private CUDA libraries are available. The file test prints its transcript to stdout; ordinary operation sends text only to the overlay.

Validated on Ubuntu/GNOME with an RTX 5060: all four physical playback outputs linked to caption monitors, with no microphone links; a 6.84-second Japanese clip produced its first partial caption at 1.21 seconds and the full final caption at 7.32 seconds. The overlay retained the X11 above-window state after another window gained focus. Toggling off removed all capture streams. Four automated audio/segmentation tests passed. Handy's settings checksum and existing shortcut were unchanged.

## Remove

Stop with `live-captions off`. Remove only the `live-captions/` entry from GNOME's custom-keybindings list, then remove `~/.local/bin/live-captions`, `~/.local/share/applications/live-captions.desktop`, and `~/.config/systemd/user/live-captions.service`; run `systemctl --user daemon-reload`. Delete `~/.local/share/live-captions/` to reclaim the model and runtime space. The original keyboard shortcut list is recorded under `~/.local/state/live-captions/` for reference; do not restore it wholesale over newer shortcuts.
