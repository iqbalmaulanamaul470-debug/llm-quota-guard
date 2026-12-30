import unittest

from llm_quota_guard.fallback import build_fallback_chain, render_fallback_chain


class FallbackTests(unittest.TestCase):
    def test_healthy_order(self):
        probes = [
            {"provider": "gemini", "model": "m1", "ok": True, "p50_ms": 900},
            {"provider": "ollama", "model": "m2", "ok": True, "p50_ms": 20},
            {"provider": "openrouter", "model": "m3", "ok": True, "p50_ms": 400},
        ]
        quotas = [
            {"provider": "ollama", "model": "m2", "known": True, "remaining": 100},
            {"provider": "openrouter", "model": "m3", "known": True, "remaining": 10},
            {"provider": "gemini", "model": "m1", "known": True, "remaining": 0},
        ]
        steps = build_fallback_chain(probes, quotas, default_order=["gemini"])
        self.assertEqual(steps[0]["provider"], "ollama")
        self.assertEqual(steps[1]["provider"], "openrouter")
        self.assertFalse(any(s["provider"] == "gemini" for s in steps))

    def test_render_yaml(self):
        text = render_fallback_chain([{"provider": "ollama", "model": "qwen2.5:3b", "reason": "local and healthy"}])
        self.assertIn("fallback_chain:", text)
        self.assertIn("provider: ollama", text)


if __name__ == "__main__":
    unittest.main()
