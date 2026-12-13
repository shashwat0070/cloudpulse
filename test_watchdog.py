import unittest
from unittest.mock import patch
from watchdog import Policy, tick


class WatchdogTests(unittest.TestCase):
    def test_requires_consecutive_failures(self):
        p = Policy()
        self.assertEqual([p.observe(s, i) for i, s in enumerate([503, 200, 503, 503, 503])],
                         ["wait", "healthy", "wait", "wait", "reset"])

    def test_cooldown(self):
        p = Policy(threshold=1, cooldown=30)
        self.assertEqual(p.observe(503, 0), "reset")
        self.assertEqual(p.observe(503, 29), "cooldown")
        self.assertEqual(p.observe(503, 30), "reset")

    def test_unknown_failure_is_not_reset(self):
        p = Policy(threshold=1)
        for status in (None, 401, 404, 500, 302):
            self.assertEqual(p.observe(status, 0), "investigate")

    @patch("watchdog.request_status", return_value=503)
    def test_dry_run(self, request):
        event = tick(Policy(threshold=1), 8000, False, 0)
        self.assertEqual(event["decision"], "reset")
        request.assert_called_once_with(8000, "/health")

    @patch("watchdog.request_status", side_effect=[503, 200, 200])
    def test_apply_verifies_recovery(self, request):
        event = tick(Policy(threshold=1), 8000, True, 0)
        self.assertTrue(event["verified_healthy"])
        request.assert_any_call(8000, "/demo/reset", "POST")

    @patch("watchdog.request_status", side_effect=[503, 404, 503])
    def test_failed_recovery_is_visible(self, request):
        event = tick(Policy(threshold=1), 8000, True, 0)
        self.assertEqual(event["reset_status"], 404)
        self.assertFalse(event["verified_healthy"])


if __name__ == "__main__":
    unittest.main()
