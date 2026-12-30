from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


def _get(data: dict, *keys: str, default: Any = None) -> Any:
    for key in keys:
        if isinstance(data, dict) and key in data and data[key] is not None:
            return data[key]
    return default


def _tokens(data: dict) -> int:
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    total = _get(usage, "total_tokens", "total", "tokens")
    if total is None:
        total = _get(data, "total_tokens", "tokens")
    if total is None:
        prompt = _get(usage, "prompt_tokens", "prompt") or _get(data, "prompt_tokens", "prompt") or 0
        completion = _get(usage, "completion_tokens", "completion") or _get(data, "completion_tokens", "completion") or 0
        total = int(prompt) + int(completion)
    try:
        return int(total or 0)
    except (TypeError, ValueError):
        return 0


def _event_line(line: str) -> dict | None:
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def load_events(paths: Iterable[str | Path]) -> tuple[list[dict[str, Any]], list[str]]:
    events: list[dict[str, Any]] = []
    bad_lines: list[str] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.exists():
            bad_lines.append(f"missing log: {path}")
            continue
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                event = _event_line(line)
                if event is None:
                    if line.strip():
                        bad_lines.append(f"{path}:{lineno}: invalid JSON")
                    continue
                event["_source"] = str(path)
                event["_line"] = lineno
                events.append(event)
    return events, bad_lines


def _day_of(event: dict[str, Any]) -> str | None:
    ts = _get(event, "ts", "timestamp", "time", "date", default="")
    if isinstance(ts, (int, float)):
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        except Exception:
            return None
    text = str(ts)
    return text[:10] if len(text) >= 10 else None


def summarize_usage(events: Iterable[dict[str, Any]], *, day: str | None = None) -> dict[str, Any]:
    providers: dict[str, Any] = defaultdict(lambda: {"events": 0, "tokens": 0, "errors": 0, "models": {}})
    for event in events:
        if day and _day_of(event) != day:
            continue
        provider = str(_get(event, "provider", "provider_name", default="unknown"))
        model = str(_get(event, "model", "model_name", default="unknown"))
        status = str(_get(event, "status", "state", default="ok"))
        is_error = status.lower() not in {"ok", "success", "completed", "done", "200"}
        entry = providers[provider]
        entry["events"] += 1
        entry["tokens"] += _tokens(event)
        if is_error:
            entry["errors"] += 1
        model_entry = entry["models"].setdefault(model, {"events": 0, "tokens": 0, "errors": 0})
        model_entry["events"] += 1
        model_entry["tokens"] += _tokens(event)
        if is_error:
            model_entry["errors"] += 1
    return {
        "day": day,
        "providers": {
            name: {
                "events": data["events"],
                "tokens": data["tokens"],
                "errors": data["errors"],
                "models": data["models"],
            }
            for name, data in sorted(providers.items())
        },
    }
