#!/usr/bin/python3
"""Install this user's caption runtime, desktop toggle, and keyboard shortcut."""
import argparse
import ast
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from config import DATA, MODEL_REVISION, MODEL_SOURCE, PACKAGE, SERVICE, STATE, save_preferences


def command(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-runtime", action="store_true")
    args = parser.parse_args()
    for name in ["pw-record", "pw-dump", "systemctl", "gsettings"]:
        if not shutil.which(name):
            raise SystemExit(f"Required program is missing: {name}")
    DATA.mkdir(parents=True, exist_ok=True)
    STATE.mkdir(parents=True, exist_ok=True)
    if not args.skip_runtime:
        command("uv", "venv", "--python", "3.12", str(DATA / "venv"), "--allow-existing")
        command("uv", "pip", "install", "--python", str(DATA / "venv/bin/python"),
                "-r", str(PACKAGE / "requirements.txt"))
        code = ("from huggingface_hub import snapshot_download; "
                f"snapshot_download({MODEL_SOURCE!r},revision={MODEL_REVISION!r},local_dir={str(DATA / 'models/turbo')!r},"
                "allow_patterns=['model.bin','config.json','tokenizer.json','vocabulary.*','preprocessor_config.json'])")
        download_env = os.environ.copy()
        # HTTPX rejects a generic socks:// fallback even when HTTP proxies exist.
        if download_env.get("HTTPS_PROXY") or download_env.get("https_proxy"):
            for key in ["ALL_PROXY", "all_proxy"]:
                if download_env.get(key, "").startswith("socks://"):
                    download_env.pop(key)
        command(str(DATA / "venv/bin/python"), "-c", code, env=download_env)
    save_preferences({})
    binary = Path.home() / ".local/bin/live-captions"
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text("#!/bin/sh\nexec /usr/bin/python3 " + shlex.quote(str(PACKAGE / "launcher.py")) + ' "$@"\n')
    binary.chmod(0o755)
    units = Path.home() / ".config/systemd/user"
    units.mkdir(parents=True, exist_ok=True)
    (units / SERVICE).write_text(f"""[Unit]
Description=Live captions for computer audio
After=graphical-session.target pipewire.service
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 "{PACKAGE / 'overlay.py'}"
Environment=GDK_BACKEND=x11
Environment=PYTHONDONTWRITEBYTECODE=1
KillMode=control-group
TimeoutStopSec=8
Restart=no
""")
    apps = Path.home() / ".local/share/applications"
    apps.mkdir(parents=True, exist_ok=True)
    (apps / "live-captions.desktop").write_text(f"""[Desktop Entry]
Type=Application
Name=Live Captions
Comment=Toggle live captions for computer audio
Exec={binary}
Icon=preferences-desktop-accessibility
Terminal=false
Categories=AudioVideo;Accessibility;
Keywords=captions;subtitles;Japanese;Whisper;
StartupNotify=false
""")
    schema = "org.gnome.settings-daemon.plugins.media-keys"
    existing = command("gsettings", "get", schema, "custom-keybindings", capture_output=True, text=True).stdout.strip()
    paths = ast.literal_eval(existing.removeprefix("@as "))
    key = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/live-captions/"
    backup = STATE / "keyboard-shortcuts-before.json"
    if not backup.exists():
        backup.write_text(json.dumps(paths, indent=2) + "\n")
    binding_schema = "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:" + key
    for name, value in [("name", "Toggle Live Captions"), ("command", str(binary)), ("binding", "<Super><Alt>c")]:
        command("gsettings", "set", binding_schema, name, value)
    if key not in paths:
        command("gsettings", "set", schema, "custom-keybindings", repr([*paths, key]))
    command("systemctl", "--user", "daemon-reload")
    print("Installed. Toggle with Super+Alt+C or the Live Captions application.")


if __name__ == "__main__":
    main()
