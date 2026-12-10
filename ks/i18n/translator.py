"""Lightweight IT/EN internationalization helpers for Kitchen System."""

import json
from pathlib import Path

SUPPORTED_LANGUAGES = ("it", "en")
_I18N_DIR = Path(__file__).resolve().parent
_CURRENT_LANG = "it"
_TRANSLATIONS: dict[str, str] = {}


def load_language(lang: str) -> str:
    """Load translations for the given language code. In: lang (str: 'it' or 'en'). Out: active lang code (str)."""
    global _CURRENT_LANG, _TRANSLATIONS
    code = lang if lang in SUPPORTED_LANGUAGES else "it"
    path = _I18N_DIR / f"{code}.json"
    with open(path, "r", encoding="utf-8") as f:
        _TRANSLATIONS = json.load(f)
    _CURRENT_LANG = code
    return _CURRENT_LANG


def get_language() -> str:
    """Return the currently loaded language code. In: none. Out: lang code (str)."""
    return _CURRENT_LANG


def t(key: str, **kwargs) -> str:
    """Translate a key using the active language dictionary. In: key (str), kwargs (format values). Out: translated text (str)."""
    if not _TRANSLATIONS:
        load_language(_CURRENT_LANG)
    text = _TRANSLATIONS.get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except KeyError:
            return text
    return text
