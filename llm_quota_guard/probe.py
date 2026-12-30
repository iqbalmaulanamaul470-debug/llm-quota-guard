from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, asdict
from typing import Any

from .providers import ProviderSpec, auth_headers


@dataclass
class ProbeResult:
    provider: str
    model: str
    ok: bool
    latency_ms: int | None
    status_code: int | None
    error_class: str
    detail: str


def _classify(status: int | None, body: str) -> str:
    if status == 429:
        return "rate_limited"
    if status in {502, 503, 504}:
        return "unavailable"
    if status in {401, 403}:
        return "auth"
    if status is not None and status >= 400:
        return "client_error"
    if not body:
        return "empty_response"
    lowered = body.lower()
    if "429" in lowered or "rate limit" in lowered:
        return "rate_limited"
    if "503" in lowered or "unavailable" in lowered:
        return "unavailable"
    if "unauthorized" in lowered or "invalid api key" in lowered:
        return "auth"
    return "ok"


def _request(spec: ProviderSpec, timeout: float) -> tuple[int | None, dict[str, str], str, float]:
    url = spec.base_url.rstrip("/")
    headers = auth_headers(spec)
    started = time.perf_counter()
    if spec.name == "ollama":
        url = f"{url}/api/chat"
        payload = {
            "model": spec.model,
            "messages": [{"role": "user", "content": "ping"}],
            "stream": False,
            "options": {"num_predict": 4},
        }
    elif spec.name == "gemini":
        url = f"{url}/models/{spec.model}:generateContent"
        payload = {"contents": [{"role": "user", "parts": [{"text": "ping"}]}]}
    else:
        url = f"{url}/chat/completions"
        payload = {
            "model": spec.model,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 4,
        }
    data = json.dumps(payload).encode("utf-8")
    headers["Content-Length"] = str(len(data))
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            status = resp.status
            resp_headers = dict(resp.headers)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        status = exc.code
        resp_headers = dict(exc.headers or {})
    except Exception as exc:
        return None, {}, str(exc), (time.perf_counter() - started) * 1000
    return status, resp_headers, body, (time.perf_counter() - started) * 1000


def probe(spec: ProviderSpec, *, timeout: float = 15.0) -> ProbeResult:
    status, _headers, body, latency_ms = _request(spec, timeout)
    if status is None:
        return ProbeResult(spec.name, spec.model, False, None, None, "transport_error", body[:300])
    error_class = _classify(status, body)
    return ProbeResult(
        provider=spec.name,
        model=spec.model,
        ok=status is not None and 200 <= status < 300 and error_class == "ok",
        latency_ms=int(latency_ms),
        status_code=status,
        error_class=error_class,
        detail=body[:300],
    )


def benchmark(spec: ProviderSpec, *, trials: int = 3, timeout: float = 15.0) -> dict[str, Any]:
    results = [probe(spec, timeout=timeout) for _ in range(max(1, trials))]
    latencies = [r.latency_ms for r in results if r.latency_ms is not None]
    latencies_sorted = sorted(latencies)

    def pct(p: float) -> int | None:
        if not latencies_sorted:
            return None
        k = max(0, min(len(latencies_sorted) - 1, int(round(p * (len(latencies_sorted) - 1)))))
        return latencies_sorted[k]

    status_codes: dict[str, int] = {}
    error_classes: dict[str, int] = {}
    for r in results:
        status_codes[str(r.status_code)] = status_codes.get(str(r.status_code), 0) + 1
        error_classes[r.error_class] = error_classes.get(r.error_class, 0) + 1
    return {
        "provider": spec.name,
        "model": spec.model,
        "trials": len(results),
        "ok": sum(1 for r in results if r.ok),
        "latency_ms": latencies,
        "p50_ms": pct(0.50),
        "p95_ms": pct(0.95),
        "status_codes": status_codes,
        "error_classes": error_classes,
        "results": [asdict(r) for r in results],
    }
