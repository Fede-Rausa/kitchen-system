"""Global application configuration (app_config.json) stored outside individual projects."""

import json
from pathlib import Path

DEFAULT_CONFIG_PATH = Path.cwd() / "app_config.json"


def default_app_config(base_dir: Path | None = None) -> dict:
    """Build default global app configuration. In: base_dir (Path or None). Out: config dict."""
    projects_dir = (base_dir / "projects") if base_dir is not None else (Path.cwd() / "projects")
    return {
        "language": "it",
        "projects_base_dir": str(projects_dir),
        "last_opened_project": None,
    }


def load_app_config(config_path: Path | str = DEFAULT_CONFIG_PATH) -> dict:
    """Load global app_config.json, creating it with defaults if missing. In: config_path (Path|str). Out: config dict."""
    path = Path(config_path)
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
    merged = {**defaults, **{k: v for k, v in loaded.items() if k in defaults}}
    return merged


def save_app_config(config: dict, config_path: Path | str = DEFAULT_CONFIG_PATH) -> None:
    """Persist global app configuration to disk. In: config (dict), config_path (Path|str). Out: None (writes JSON file)."""
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
