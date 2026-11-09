#!/usr/bin/python3
"""Single shortcut/application entry point to toggle the caption service."""
import fcntl
import os
import subprocess
import sys
from pathlib import Path

from config import SERVICE, VERSION


def run(*args, **kwargs):
    return subprocess.run(["systemctl", "--user", *args], **kwargs)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "toggle"
    if action == "--version":
        print(VERSION)
        return
    if action == "--help":
        print("live-captions [toggle|on|off|status|--version]")
        return
    if action not in {"toggle", "on", "off", "status"}:
        raise SystemExit("Expected toggle, on, off, or status")
    runtime = Path(os.getenv("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
    with (runtime / "live-captions-toggle.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = run("show", SERVICE, "--property=ActiveState", "--value", capture_output=True, text=True).stdout.strip()
        active = state in {"active", "activating", "reloading"}
        if action == "status":
            print("on" if active else "off")
            return
        if action == "off" or (action == "toggle" and active):
            run("stop", SERVICE, check=True)
        else:
            names = [key for key in ["DISPLAY", "XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"] if key in os.environ]
            if names:
                run("import-environment", *names, check=True)
            run("start", SERVICE, check=True)


if __name__ == "__main__":
    main()
