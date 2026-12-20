"""Global application configuration (app_config.json) stored beside the app."""

import json
import sys
from pathlib import Path


def application_dir() -> Path:
    """Return the executable folder when frozen, otherwise the repository root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def default_app_config(base_dir: Path | None = None) -> dict:
    """Build default global app configuration."""
    root = base_dir if base_dir is not None else application_dir()
    return {
        "language": "it",
        "projects_base_dir": str(root / "projects"),
        "last_opened_project": None,
    }


def _config_path(config_path: Path | str | None = None) -> Path:
    return Path(config_path) if config_path is not None else application_dir() / "app_config.json"


def load_app_config(config_path: Path | str | None = None) -> dict:
    """Load global app_config.json, creating it with defaults if missing."""
    path = _config_path(config_path)
    defaults = default_app_config(path.parent)
    if not path.exists():
        save_app_config(defaults, path)
        return defaults
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
    except (OSError, json.JSONDecodeError):
        save_app_config(defaults, path)
        return defaults
    return {**defaults, **{k: v for k, v in loaded.items() if k in defaults}}


def save_app_config(config: dict, config_path: Path | str | None = None) -> None:
    """Persist global app_config.json."""
    path = _config_path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
