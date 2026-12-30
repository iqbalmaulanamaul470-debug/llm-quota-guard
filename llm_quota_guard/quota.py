from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class Quota:
    provider: str
    model: str
    daily_limit: int | None
    used: int
    remaining: int | None
    known: bool

    @property
    def exhausted(self) -> bool:
        return self.known and self.remaining is not None and self.remaining <= 0


def estimate_quota(
    usage: dict[str, Any],
    quotas: dict[str, Any],
) -> list[Quota]:
    """Estimate per-provider/model usage from a Hermes log summary."""
    used_by_provider: dict[str, dict[str, int]] = {}
    for provider, data in (usage.get("providers") or {}).items():
        models = data.get("models") or {}
        used_by_provider[provider] = {
            str(model): int(payload.get("tokens", 0) or 0) for model, payload in models.items()
        }

    out: list[Quota] = []
    seen: set[tuple[str, str]] = set()
    for provider, by_model in used_by_provider.items():
        for model, used in by_model.items():
            key = (provider, model)
            seen.add(key)
            limit = _lookup_limit(quotas, provider, model)
            if limit == 0:
                # 0 means local/unlimited in this tool's config convention.
                out.append(Quota(provider, model, None, used, None, False))
                continue
            remaining = None if limit is None else limit - used
            out.append(Quota(provider, model, limit, used, remaining, limit is not None))
    # Include configured quotas that had no log events.
    for provider, by_model in (quotas or {}).items():
        if not isinstance(by_model, dict):
            continue
        for model, limit in by_model.items():
            key = (provider, str(model))
            if key in seen:
                continue
            used = used_by_provider.get(provider, {}).get(str(model), 0)
            limit_int = int(limit) if limit is not None else None
            if limit_int == 0:
                # 0 means local/unlimited in this tool's config convention.
                out.append(Quota(provider, str(model), None, used, None, False))
                continue
            remaining = None if limit_int is None else limit_int - used
            out.append(Quota(provider, str(model), limit_int, used, remaining, limit_int is not None))
    return out


def _lookup_limit(quotas: dict[str, Any], provider: str, model: str) -> int | None:
    by_model = quotas.get(provider)
    if isinstance(by_model, dict) and model in by_model:
        value = by_model[model]
        return None if value is None else int(value)
    # Allow a provider-wide default only if explicitly set.
    if isinstance(by_model, dict) and "__default__" in by_model:
        value = by_model["__default__"]
        return None if value is None else int(value)
    return None
