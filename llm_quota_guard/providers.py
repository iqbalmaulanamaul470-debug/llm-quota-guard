from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    kind: str
    base_url: str
    model: str
    api_key_env: str | None


def provider_specs(config: dict[str, Any]) -> list[ProviderSpec]:
    specs: list[ProviderSpec] = []
    providers = config.get("providers", {})
    for name, raw in providers.items():
        if not raw.get("enabled", True):
            continue
        specs.append(
            ProviderSpec(
                name=name,
                kind=name,
                base_url=raw.get("base_url", _default_base(name)),
                model=raw.get("model", _default_model(name)),
                api_key_env=raw.get("api_key_env"),
            )
        )
    return specs


def _default_base(name: str) -> str:
    return {
        "gemini": "https://generativelanguage.googleapis.com/v1beta",
        "openrouter": "https://openrouter.ai/api/v1",
        "nous": "https://api.nousresearch.com/v1",
        "ollama": "http://127.0.0.1:11434",
    }.get(name, "")


def _default_model(name: str) -> str:
    return {
        "gemini": "gemini-2.0-flash",
        "openrouter": "openai/gpt-4o-mini",
        "nous": "default",
        "ollama": "qwen2.5:3b",
    }.get(name, "")


def auth_headers(spec: ProviderSpec) -> dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if spec.api_key_env:
        import os

        key = os.environ.get(spec.api_key_env)
        if not key:
            return headers
        if spec.name == "gemini":
            headers["x-goog-api-key"] = key
        else:
            headers["Authorization"] = f"Bearer {key}"
    return headers
