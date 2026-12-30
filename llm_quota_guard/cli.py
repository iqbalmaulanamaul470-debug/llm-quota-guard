from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .config import load_config
from .fallback import build_fallback_chain, render_fallback_chain
from .hermes_logs import load_events, summarize_usage
from .probe import benchmark, probe
from .providers import provider_specs
from .quota import estimate_quota


def _load_json(path: str) -> Any:
    return json.loads(Path(path).expanduser().read_text(encoding="utf-8"))


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    specs = provider_specs(cfg)
    if args.provider:
        specs = [s for s in specs if s.name == args.provider]
    results = []
    for spec in specs:
        r = probe(spec, timeout=args.timeout)
        results.append(r.__dict__)
    if args.json:
        _print_json({"results": results})
    else:
        print(f"{'provider':12} {'model':28} {'ok':5} {'ms':>8} {'status':>7} error")
        for r in results:
            print(f"{r['provider']:12} {r['model'][:28]:28} {str(r['ok']):5} {str(r['latency_ms'] or '-'):>8} {str(r['status_code'] or '-'):>7} {r['error_class']}")
    return 0


def cmd_benchmark(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    specs = provider_specs(cfg)
    if args.provider:
        specs = [s for s in specs if s.name == args.provider]
    if not specs:
        print("No matching provider", file=sys.stderr)
        return 2
    out = [benchmark(spec, trials=args.trials, timeout=args.timeout) for spec in specs]
    if args.json:
        _print_json({"results": out})
    else:
        for r in out:
            print(f"{r['provider']} {r['model']}: ok {r['ok']}/{r['trials']} p50={r['p50_ms']}ms p95={r['p95_ms']}ms errors={r['error_classes']}")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    events, bad = load_events(args.logs)
    summary = summarize_usage(events, day=args.day)
    if args.json:
        _print_json({"summary": summary, "bad_lines": bad})
    else:
        print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
        if bad:
            print(f"Warnings: {len(bad)} unreadable log lines", file=sys.stderr)
    return 0


def cmd_fallback(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    specs = provider_specs(cfg)
    if args.provider:
        specs = [s for s in specs if s.name == args.provider]
    if args.skip_probe:
        probe_results = [
            {
                "provider": s.name,
                "model": s.model,
                "ok": True,
                "p50_ms": 0 if s.name == "ollama" else 100000,
                "status_code": None,
                "error_class": "skipped",
            }
            for s in specs
        ]
    else:
        probe_results = []
        for s in specs:
            r = probe(s, timeout=args.timeout).__dict__
            r["p50_ms"] = r.get("latency_ms")
            probe_results.append(r)
    events, _bad = load_events(args.logs or (cfg.get("logs", {}) or {}).get("paths", []))
    usage = summarize_usage(events, day=(args.day or (cfg.get("logs", {}) or {}).get("day")))
    quotas = [q.__dict__ for q in estimate_quota(usage, cfg.get("quotas", {}))]
    steps = build_fallback_chain(
        probe_results,
        quotas,
        default_order=(cfg.get("defaults", {}) or {}).get("order"),
    )
    block = render_fallback_chain(steps)
    if args.out:
        Path(args.out).expanduser().write_text(block + "\n", encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(block)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="llm-quota-guard", description="Monitor LLM providers and generate fallback chains.")
    parser.add_argument("--config", default=None, help="Path to config.json.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="Probe providers.")
    p_status.add_argument("--config")
    p_status.add_argument("--provider")
    p_status.add_argument("--timeout", type=float, default=15.0)
    p_status.add_argument("--json", action="store_true")
    p_status.set_defaults(func=cmd_status)

    p_bench = sub.add_parser("benchmark", help="Benchmark one or more providers.")
    p_bench.add_argument("--config")
    p_bench.add_argument("--provider")
    p_bench.add_argument("--trials", type=int, default=3)
    p_bench.add_argument("--timeout", type=float, default=15.0)
    p_bench.add_argument("--json", action="store_true")
    p_bench.set_defaults(func=cmd_benchmark)

    p_logs = sub.add_parser("logs", help="Summarize Hermes JSONL logs.")
    p_logs.add_argument("--logs", nargs="+", default=[])
    p_logs.add_argument("--day")
    p_logs.add_argument("--json", action="store_true")
    p_logs.set_defaults(func=cmd_logs)

    p_fallback = sub.add_parser("fallback", help="Generate a YAML fallback chain.")
    p_fallback.add_argument("--config")
    p_fallback.add_argument("--logs", nargs="+", default=None)
    p_fallback.add_argument("--day")
    p_fallback.add_argument("--provider")
    p_fallback.add_argument("--out")
    p_fallback.add_argument("--skip-probe", action="store_true")
    p_fallback.add_argument("--timeout", type=float, default=15.0)
    p_fallback.set_defaults(func=cmd_fallback)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
