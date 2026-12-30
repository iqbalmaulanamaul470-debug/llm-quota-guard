import unittest

from llm_quota_guard.hermes_logs import load_events, summarize_usage


class LogTests(unittest.TestCase):
    def test_summarize_usage(self):
        events = [
            {"ts": "2026-12-30T10:00:00Z", "provider": "gemini", "model": "gemini-2.0-flash", "usage": {"total_tokens": 200}, "status": "ok"},
            {"ts": "2026-12-30T10:01:00Z", "provider": "gemini", "model": "gemini-2.0-flash", "usage": {"total_tokens": 100}, "status": "ok"},
            {"ts": "2026-12-30T10:02:00Z", "provider": "ollama", "model": "qwen2.5:3b", "usage": {"total_tokens": 50}, "status": "ok"},
        ]
        summary = summarize_usage(events, day="2026-12-30")
        self.assertEqual(summary["providers"]["gemini"]["tokens"], 300)
        self.assertEqual(summary["providers"]["ollama"]["tokens"], 50)

    def test_load_events_jsonl(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "logs.jsonl"
            p.write_text('{"provider":"a","model":"m","usage":{"total_tokens":1}}\nnot json\n', encoding="utf-8")
            events, bad = load_events([p])
            self.assertEqual(len(events), 1)
            self.assertEqual(len(bad), 1)


if __name__ == "__main__":
    unittest.main()
