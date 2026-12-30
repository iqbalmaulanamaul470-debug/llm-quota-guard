# llm-quota-guard

A small CLI for monitoring multi-provider LLM setups and generating a fallback chain block for `config.yaml`.

Providers covered by default:

- Gemini
- OpenRouter
- Nous Portal
- Ollama (local)

It probes latency and errors, detects early `429`/`503`/auth failures, estimates daily usage from Hermes logs when available, and orders a fallback chain so the safest/lowest-latency available provider comes first.

> This is an operational helper, not a quota-accounting system. It can only estimate what it can see in the logs you give it. Always check the provider dashboard for authoritative usage.

## What it does

- Benchmarks providers with a tiny prompt and reports p50/p95 latency, HTTP status, and error class.
- Detects `429` rate limits, `503`/gateway unavailability, `401`/`403` auth problems, and transport errors.
- Parses JSONL Hermes logs containing provider/model/token usage.
- Estimates remaining daily quota per provider/model from a configured daily limit.
- Generates a YAML fallback chain suitable for pasting into `config.yaml`.
- Never prints API keys. Credentials are read from environment variables.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

No third-party runtime dependencies are required; the CLI uses the standard library.

## Quickstart

```bash
export GEMINI_API_KEY="..."
export OPENROUTER_API_KEY="..."
export NOUS_API_KEY="..."

llm-quota-guard status --config config.example.json
llm-quota-guard benchmark --provider openrouter --model openai/gpt-4o-mini --trials 3
llm-quota-guard fallback --config config.example.json --logs ~/logs/hermes.jsonl --out fallback-block.yaml
cat fallback-block.yaml
```

For Ollama only:

```bash
llm-quota-guard status --provider ollama --model qwen2.5:3b
```

## Configuration

`config.example.json`:

```json
{
  "providers": {
    "gemini": {
      "enabled": true,
      "model": "gemini-2.0-flash",
      "api_key_env": "GEMINI_API_KEY",
      "base_url": "https://generativelanguage.googleapis.com/v1beta"
    },
    "openrouter": {
      "enabled": true,
      "model": "openai/gpt-4o-mini",
      "api_key_env": "OPENROUTER_API_KEY",
      "base_url": "https://openrouter.ai/api/v1"
    },
    "nous": {
      "enabled": true,
      "model": "default",
      "api_key_env": "NOUS_API_KEY",
      "base_url": "https://api.nousresearch.com/v1"
    },
    "ollama": {
      "enabled": true,
      "model": "qwen2.5:3b",
      "api_key_env": null,
      "base_url": "http://127.0.0.1:11434"
    }
  },
  "quotas": {
    "gemini": {"gemini-2.0-flash": 1000000},
    "openrouter": {"openai/gpt-4o-mini": 500000},
    "nous": {"default": 200000},
    "ollama": {"qwen2.5:3b": 0}
  },
  "defaults": {
    "order": ["ollama", "nous", "openrouter", "gemini"]
  },
  "logs": {
    "paths": ["~/logs/hermes.jsonl"],
    "day": "2026-12-30"
  }
}
```

Set `quotas` to `0` for local/unlimited providers so they are not treated as exhausted. If a provider/model has no quota entry, remaining usage is unknown and the tool will not block it solely on quota.

## Hermes log format

The log parser expects JSON Lines. Each line should include a timestamp, provider/model, and token usage. Example:

```json
{"ts":"2026-12-30T10:00:00Z","provider":"gemini","model":"gemini-2.0-flash","usage":{"prompt_tokens":120,"completion_tokens":80,"total_tokens":200},"status":"ok"}
```

Supported shapes include `usage.total_tokens`, `usage.total`, top-level `total_tokens`, `tokens`, or `prompt_tokens` + `completion_tokens`. Missing values count as zero and are reported as such.

If your Hermes logs use a different schema, map them into this shape before using `fallback`.

## Commands

### `status`

Probe all enabled providers and print a table/JSON:

```bash
llm-quota-guard status --config config.example.json --json
```

### `benchmark`

Benchmark one provider/model:

```bash
llm-quota-guard benchmark --provider openrouter --model openai/gpt-4o-mini --trials 5 --json
```

Output includes `latency_ms` samples, `p50_ms`, `p95_ms`, `status_codes`, `error_classes`, and `ok`.

### `logs`

Summarize token usage from JSONL logs:

```bash
llm-quota-guard logs --logs ~/logs/hermes.jsonl --day 2026-12-30 --json
```

### `fallback`

Generate a fallback chain:

```bash
llm-quota-guard fallback --config config.example.json --logs ~/logs/hermes.jsonl --out fallback-block.yaml
```

The generated block looks like:

```yaml
fallback_chain:
  - provider: ollama
    model: qwen2.5:3b
    reason: local and healthy; latency 12ms
  - provider: nous
    model: default
    reason: healthy; p50 430ms
  - provider: openrouter
    model: openai/gpt-4o-mini
    reason: quota remaining; p50 610ms
```

Paste the block into your `config.yaml` under the key your client expects. The tool only generates the chain; it does not modify your config.

## How the chain is ordered

1. Include healthy providers with a usable quota.
2. Put local/Ollama first when it is healthy and not rate-limited.
3. Sort remote providers by p50 latency, with stable tie-breaking.
4. Exclude providers with `429`, `503`, `502`, `504`, auth errors, or no remaining quota when the quota is known.
5. If nothing is healthy, emit the configured default order with warnings so you can inspect manually.

## Safety and privacy

- API keys are read from env vars and are never written to output files.
- Log paths can contain private conversation data. Keep logs local and do not paste them into public issues.
- The probe sends a one-token prompt; it is not a real chat request.
- `fallback` does not auto-apply changes.

## Tests

```bash
python -m pytest -q
```

or:

```bash
python -m unittest discover -s tests -v
```

## Limitations

- Provider quotas and reset times vary; the tool cannot know them without provider APIs or manual config.
- Hermes log schemas can change. If logs are not JSON Lines, usage will be zero/unknown.
- A successful probe only means the endpoint responds; it does not guarantee the model is appropriate for your task.
- Ollama local quota is assumed unlimited by default (`0`).

## License

MIT. See `LICENSE`.
