"""Paths and preferences shared by the desktop overlay and recognition worker."""
import json
import os
from pathlib import Path

VERSION = "0.1.0"
PACKAGE = Path(__file__).resolve().parent
DATA = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share")) / "live-captions"
CONFIG = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "live-captions/config.json"
STATE = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local/state")) / "live-captions"
SERVICE = "live-captions.service"
MODEL_SOURCE = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
MODEL_REVISION = "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
DEFAULTS = {"model": str(DATA / "models/turbo"), "language": "ja", "font_size": 24}
LANGUAGES = {"ja": "Japanese", "auto": "Auto detect", "en": "English", "ru": "Russian"}


def preferences():
    try:
        return DEFAULTS | json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        return DEFAULTS.copy()


def save_preferences(values):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temporary = CONFIG.with_suffix(".tmp")
    temporary.write_text(json.dumps(preferences() | values, indent=2) + "\n")
    temporary.replace(CONFIG)


def worker_environment():
    env = os.environ.copy()
    libraries = sorted((DATA / "venv/lib").glob("python*/site-packages/nvidia/*/lib"))
    env["LD_LIBRARY_PATH"] = ":".join(map(str, libraries)) + ":" + env.get("LD_LIBRARY_PATH", "")
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env["HF_HUB_OFFLINE"] = "1"
    env["OMP_NUM_THREADS"] = "4"
    return env
