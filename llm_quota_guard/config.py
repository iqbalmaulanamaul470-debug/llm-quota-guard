from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "providers": {
        "gemini": {"enabled": True, "model": "gemini-2.0-flash", "api_key_env": "GEMINI_API_KEY"},
        "openrouter": {"enabled": True, "model": "openai/gpt-4o-mini", "api_key_env": "OPENROUTER_API_KEY"},
        "nous": {"enabled": True, "model": "default", "api_key_env": "NOUS_API_KEY"},
        "ollama": {"enabled": True, "model": "qwen2.5:3b", "api_key_env": None},
    },
    "quotas": {},
    "defaults": {"order": ["ollama", "nous", "openrouter", "gemini"]},
    "logs": {"paths": [], "day": None},
}


def load_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))  # deep-ish copy
    if path is None:
        candidate = Path("config.json")
        path = candidate if candidate.exists() else None
    if path is not None:
        p = Path(path).expanduser()
        if not p.exists():
            raise FileNotFoundError(p)
        loaded = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError("Config must be a JSON object")
        _merge(cfg, loaded)
    return cfg


def _merge(base: dict, override: dict) -> None:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
