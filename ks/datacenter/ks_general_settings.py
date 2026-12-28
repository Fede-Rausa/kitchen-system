"""Per-project settings (projects/<name>/json/settings.json) and safe printer discovery."""

import json
import os
from pathlib import Path
import tempfile

VALID_SEPARATORS = (";", "\t", "|")
VALID_APPEARANCE_MODES = ("dark", "light")
VALID_COLOR_THEMES = ("blue", "dark-blue", "green")
SUPPORTED_CURRENCIES = ("€", "$", "£", "CHF")


class UnreadableSettingsError(ValueError):
    """Raised when an existing settings.json file cannot be read or parsed as a JSON object."""


def _write_json_safe(path: Path, payload: object) -> None:
    """Write JSON to a temp file in the same directory, close it, and replace target on success. In: path (Path), payload (object). Out: None."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def default_project_settings(csv_separator: str = ";") -> dict:
    """Build default settings for a project. In: csv_separator (str). Out: settings dict."""
    sep = csv_separator if csv_separator in VALID_SEPARATORS else ";"
    return {
        "printer_name": None,
        "receipt_copies": 1,
        "receipt_template": "default_receipt.json",
        "currency": "€",
        "csv_separator": sep,
        "appearance_mode": "dark",
        "color_theme": "blue",
        "sql_max_rows": 100,
    }


def list_receipt_templates(project_dir: Path | str) -> list[str]:
    """List available receipt template JSON filenames in a project. In: project_dir (Path|str). Out: sorted list[str]."""
    rec_dir = Path(project_dir) / "json" / "receipts_templates"
    if not rec_dir.exists():
        return ["default_receipt.json"]
    files = sorted(p.name for p in rec_dir.glob("*.json") if p.is_file())
    return files or ["default_receipt.json"]


def is_printing_available() -> bool:
    """Check whether native Windows printing (win32print) is available. In: none. Out: bool."""
    try:
        import win32print  # noqa: F401
        return True
    except ImportError:
        return False


def list_available_printers() -> list[str]:
    """Return installed local Windows printer names, or empty list on other OSes. In: none. Out: list[str]."""
    try:
        import win32print
        printers = win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL)
        return sorted([p[2] for p in printers if len(p) > 2 and p[2]])
    except Exception:
        return []


class ProjectSettings:
    """Load, edit and save projects/<name>/json/settings.json."""

    def __init__(self, project_dir: Path | str, default_separator: str = ";"):
        """Initialize settings for a project directory. In: project_dir (Path|str), default_separator (str). Out: None (loads settings)."""
        self.project_dir = Path(project_dir)
        self.file_path = self.project_dir / "json" / "settings.json"
        self.default_separator = default_separator
        self.settings: dict = {}
        self.load()

    def load(self) -> dict:
        """Load settings.json from disk, creating defaults if missing; raise without overwriting if unreadable. In: none. Out: settings dict."""
        defaults = default_project_settings(self.default_separator)
        if not self.file_path.exists():
            self.settings = defaults
            self.save()
            return self.settings
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            raise UnreadableSettingsError(f"Unreadable settings file '{self.file_path.name}': {exc}") from exc
        if not isinstance(loaded, dict):
            raise UnreadableSettingsError(f"Invalid settings format in '{self.file_path.name}': expected JSON object.")
        self.settings = {**defaults, **{k: v for k, v in loaded.items() if k in defaults}}
        return self.settings

    def save(self) -> None:
        """Write current settings dict to settings.json via temp file + os.replace. In: none. Out: None (writes JSON)."""
        _write_json_safe(self.file_path, self.settings)

    def get(self, key: str, default=None):
        """Read one setting value. In: key (str), default (Any). Out: setting value."""
        return self.settings.get(key, default)

    def update(self, values: dict) -> dict:
        """Validate, apply and save a batch of setting updates. In: values (dict). Out: updated settings dict."""
        if "receipt_copies" in values:
            copies = int(values["receipt_copies"])
            if copies < 1:
                raise ValueError("receipt_copies must be >= 1")
            self.settings["receipt_copies"] = copies
        if "printer_name" in values:
            self.settings["printer_name"] = values["printer_name"] or None
        if "receipt_template" in values and values["receipt_template"]:
            self.settings["receipt_template"] = str(values["receipt_template"]).strip()
        if "currency" in values and values["currency"]:
            self.settings["currency"] = str(values["currency"])
        if "appearance_mode" in values and values["appearance_mode"] in VALID_APPEARANCE_MODES:
            self.settings["appearance_mode"] = values["appearance_mode"]
        if "color_theme" in values and values["color_theme"] in VALID_COLOR_THEMES:
            self.settings["color_theme"] = values["color_theme"]
        if "sql_max_rows" in values:
            max_rows = int(values["sql_max_rows"])
            if max_rows < 1:
                raise ValueError("sql_max_rows must be >= 1")
            self.settings["sql_max_rows"] = max_rows
        self.save()
        return self.settings
