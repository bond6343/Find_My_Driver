"""Persistent user settings, stored as JSON in the platform's per-user config directory."""
import json
import os
from pathlib import Path

APP_NAME = "AIConversationConverter"

DEFAULTS = {
    "output_dir": str(Path.home() / "Documents" / "AI-Conversations-Output"),
    "create_platform_subfolder": True,
    "skip_short_conversations": True,
    "date_format": "%Y-%m-%d",
}


def _config_dir() -> Path:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_NAME


def _config_path() -> Path:
    return _config_dir() / "settings.json"


def load_settings() -> dict:
    settings = dict(DEFAULTS)
    path = _config_path()
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                stored = json.load(f)
            if isinstance(stored, dict):
                settings.update({k: v for k, v in stored.items() if k in DEFAULTS})
        except (OSError, json.JSONDecodeError):
            pass
    return settings


def save_settings(settings: dict) -> None:
    config_dir = _config_dir()
    try:
        config_dir.mkdir(parents=True, exist_ok=True)
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump({k: settings.get(k, DEFAULTS[k]) for k in DEFAULTS}, f, indent=2)
    except OSError:
        pass
