"""Exercise the actual FastAPI service over a loopback TCP connection."""
import os
import socket
import threading
import time
import unittest
from unittest.mock import patch

import uvicorn

from app.main import app
from watchdog import Policy, request_status, tick


class WatchdogIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sock = socket.socket()
        cls.sock.bind(("127.0.0.1", 0))
        cls.port = cls.sock.getsockname()[1]
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off", ws="none"))
        cls.thread = threading.Thread(target=cls.server.run, kwargs={"sockets": [cls.sock]}, daemon=True)
        cls.addClassCleanup(cls.stop_server)
        cls.thread.start()
        deadline = time.monotonic() + 5
        while not cls.server.started and cls.thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.01)
        if not cls.server.started:
            raise RuntimeError("Local test server failed to start")

    @classmethod
    def stop_server(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.sock.close()
        if cls.thread.is_alive():
            raise RuntimeError("Local test server failed to stop")

    def setUp(self):
        env = patch.dict(os.environ, {"CLOUDPULSE_DEMO_MODE": "true"})
        env.start()
        self.addCleanup(env.stop)
        self.assertEqual(request_status(self.port, "/demo/reset", "POST"), 200)

    def test_failure_dry_run_and_recovery(self):
        self.assertEqual(request_status(self.port, "/demo/fail", "POST"), 200)
        dry = Policy()
        self.assertEqual([tick(dry, self.port, False, t)["decision"] for t in range(3)],
                         ["wait", "wait", "reset"])
        self.assertEqual(request_status(self.port, "/health"), 503)
        apply = Policy()
        self.assertEqual(tick(apply, self.port, True, 0)["decision"], "wait")
        self.assertEqual(tick(apply, self.port, True, 1)["decision"], "wait")
        result = tick(apply, self.port, True, 2)
        self.assertEqual(result["reset_status"], 200)
        self.assertTrue(result["verified_healthy"])
        self.assertEqual(request_status(self.port, "/health"), 200)

    def test_demo_mode_disabled_blocks_remediation(self):
        self.assertEqual(request_status(self.port, "/demo/fail", "POST"), 200)
        with patch.dict(os.environ, {"CLOUDPULSE_DEMO_MODE": "false"}):
            result = tick(Policy(threshold=1), self.port, True, 0)
            self.assertEqual(result["reset_status"], 404)
            self.assertFalse(result["verified_healthy"])
            self.assertEqual(request_status(self.port, "/demo/fail", "POST"), 404)

    def test_proxy_environment_is_ignored(self):
        proxy = "http://127.0.0.1:1"
        with patch.dict(os.environ, {"http_proxy": proxy, "HTTP_PROXY": proxy,
                                    "no_proxy": "", "NO_PROXY": ""}):
            self.assertEqual(request_status(self.port, "/health"), 200)


if __name__ == "__main__":
    unittest.main()
