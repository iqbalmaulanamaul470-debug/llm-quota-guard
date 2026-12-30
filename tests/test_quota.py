import unittest

from llm_quota_guard.quota import estimate_quota


class QuotaTests(unittest.TestCase):
    def test_remaining(self):
        usage = {"providers": {"gemini": {"models": {"gemini-2.0-flash": {"tokens": 300}}}}}
        quotas = {"gemini": {"gemini-2.0-flash": 1000}}
        rows = estimate_quota(usage, quotas)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].used, 300)
        self.assertEqual(rows[0].remaining, 700)
        self.assertFalse(rows[0].exhausted)

    def test_exhausted(self):
        usage = {"providers": {"gemini": {"models": {"m": {"tokens": 1200}}}}}
        rows = estimate_quota(usage, {"gemini": {"m": 1000}})
        self.assertTrue(rows[0].exhausted)


if __name__ == "__main__":
    unittest.main()
