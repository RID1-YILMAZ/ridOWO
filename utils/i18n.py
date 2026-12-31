# This file is part of ridOWO.
#
# Internationalization (i18n) engine.
# Default/main language: "en" (English).
# Add a new language anytime by dropping a <code>.json file into utils/locales/.

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
LOCALES_DIR = Path(__file__).resolve().parent / "locales"
GLOBAL_SETTINGS_PATH = BASE_DIR / "config" / "global_settings.json"
DEFAULT_LANG = "en"

_lock = threading.RLock()
_cache: dict[str, dict[str, Any]] = {}
_current_lang: str | None = None


def _load_locale_file(code: str) -> dict[str, Any]:
    path = LOCALES_DIR / f"{code}.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def list_languages() -> list[dict[str, str]]:
    """Auto-discover all available locale JSON files in utils/locales/."""
    langs: list[dict[str, str]] = []
    if not LOCALES_DIR.is_dir():
        return langs
    for path in sorted(LOCALES_DIR.glob("*.json")):
        code = path.stem.lower()
        data = _load_locale_file(code)
        meta = data.get("_meta", {}) if isinstance(data, dict) else {}
        langs.append({
            "code": code,
            "name": str(meta.get("name", code.upper())),
            "native_name": str(meta.get("native_name", meta.get("name", code.upper()))),
        })
    return langs


def available_codes() -> list[str]:
    return [item["code"] for item in list_languages()]


def _read_configured_lang() -> str:
    if not GLOBAL_SETTINGS_PATH.is_file():
        return DEFAULT_LANG
    try:
        data = json.loads(GLOBAL_SETTINGS_PATH.read_text(encoding="utf-8"))
        lang = str(data.get("language", DEFAULT_LANG)).strip().lower()
        if lang and (LOCALES_DIR / f"{lang}.json").is_file():
            return lang
    except Exception:
        pass
    return DEFAULT_LANG


_last_cfg_mtime: float = 0.0

def get_language() -> str:
    global _current_lang, _last_cfg_mtime
    with _lock:
        try:
            mt = GLOBAL_SETTINGS_PATH.stat().st_mtime if GLOBAL_SETTINGS_PATH.is_file() else 0.0
        except Exception:
            mt = 0.0
        if _current_lang is None or mt != _last_cfg_mtime:
            _last_cfg_mtime = mt
            _current_lang = _read_configured_lang()
        return _current_lang


def reload_locales() -> None:
    global _current_lang
    with _lock:
        _cache.clear()
        _current_lang = _read_configured_lang()


def set_language(code: str, persist: bool = True) -> bool:
    """Switch active language live. Persists to config/global_settings.json if persist=True."""
    global _current_lang
    code = str(code).strip().lower()
    if not (LOCALES_DIR / f"{code}.json").is_file():
        return False
    with _lock:
        _current_lang = code
        _cache.pop(code, None)
        if persist and GLOBAL_SETTINGS_PATH.is_file():
            try:
                data = json.loads(GLOBAL_SETTINGS_PATH.read_text(encoding="utf-8"))
                data["language"] = code
                GLOBAL_SETTINGS_PATH.write_text(
                    json.dumps(data, indent=4, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
            except Exception:
                pass
    return True


def _get_dict(code: str) -> dict[str, Any]:
    with _lock:
        if code not in _cache:
            _cache[code] = _load_locale_file(code)
        return _cache[code]


def _lookup(data: dict[str, Any], key: str) -> Any:
    cur: Any = data
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def t(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """Translate dot-notation key, falling back to DEFAULT_LANG ('en') only if missing."""
    target = (lang or get_language()).strip().lower()
    val = _lookup(_get_dict(target), key)
    if val is None and target != DEFAULT_LANG:
        val = _lookup(_get_dict(DEFAULT_LANG), key)
    if val is None:
        return key
    text = str(val)
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def get_locale_bundle(lang: str | None = None) -> dict[str, Any]:
    """Return full merged locale dictionary (useful for Jinja2 templates and frontend JS)."""
    target = (lang or get_language()).strip().lower()
    base = _get_dict(DEFAULT_LANG)
    if target == DEFAULT_LANG:
        return base
    override = _get_dict(target)

    def _merge(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
        out = dict(a)
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k] = _merge(out[k], v)
            else:
                out[k] = v
        return out

    return _merge(base, override)


def _flatten_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for k, v in data.items():
        if k == "_meta":
            continue
        full = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            keys |= _flatten_keys(v, full)
        else:
            keys.add(full)
    return keys


def missing_keys(code: str) -> list[str]:
    """Return keys present in en.json that are missing in <code>.json."""
    en_keys = _flatten_keys(_get_dict(DEFAULT_LANG))
    other_keys = _flatten_keys(_get_dict(code.strip().lower()))
    return sorted(en_keys - other_keys)
