from __future__ import annotations

from typing import Any


def _healthy(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in results if r.get("ok")]


def build_fallback_chain(
    probe_results: list[dict[str, Any]],
    quotas: list[dict[str, Any]] | None = None,
    *,
    default_order: list[str] | None = None,
) -> list[dict[str, str]]:
    quotas = quotas or []
    by_key = {(q.get("provider"), q.get("model")): q for q in quotas}
    healthy = _healthy(probe_results)
    usable: list[dict[str, Any]] = []
    for r in healthy:
        q = by_key.get((r.get("provider"), r.get("model")))
        if q and q.get("known") and q.get("remaining") is not None and int(q["remaining"]) <= 0:
            continue
        usable.append(r)
    if not usable:
        # Fall back to all probed providers with warnings, in default order.
        usable = list(probe_results)
    usable.sort(key=lambda r: (r.get("p50_ms") if r.get("p50_ms") is not None else 10**9, str(r.get("provider"))))
    steps: list[dict[str, str]] = []
    for r in usable:
        reason_parts = []
        if r.get("provider") == "ollama":
            reason_parts.append("local and healthy")
        elif r.get("p50_ms") is not None:
            reason_parts.append(f"healthy; p50 {r['p50_ms']}ms")
        else:
            reason_parts.append("healthy")
        q = by_key.get((r.get("provider"), r.get("model")))
        if q and q.get("known") and q.get("remaining") is not None:
            reason_parts.append(f"quota remaining {int(q['remaining'])}")
        steps.append(
            {
                "provider": str(r.get("provider")),
                "model": str(r.get("model")),
                "reason": "; ".join(reason_parts),
            }
        )
    if not steps:
        order = default_order or []
        for provider in order:
            steps.append({"provider": provider, "model": "", "reason": "no probe data"})
    return steps


def render_fallback_chain(steps: list[dict[str, str]]) -> str:
    lines = ["fallback_chain:"]
    if not steps:
        lines.append("  []")
        return "\n".join(lines)
    for step in steps:
        lines.append("  - provider: " + str(step.get("provider", "")).replace('"', '\\"'))
        lines.append("    model: " + str(step.get("model", "")).replace('"', '\\"'))
        reason = str(step.get("reason", "")).replace('"', '\\"')
        lines.append(f"    reason: \"{reason}\"")
    return "\n".join(lines)
