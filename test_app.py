import json
import os
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

import app


class PaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, expected):
        with patch.object(app, "LOKI", None):
            conn = HTTPConnection(*self.server.server_address, timeout=3)
            conn.request("GET", path)
            res = conn.getresponse()
            data = res.read().decode()
            conn.close()
            self.assertEqual(res.status, expected)
            return data if path == "/metrics" else json.loads(data)

    def test_health(self):
        self.assertEqual(self.get("/health", 200)["status"], "ok")

    def test_pace(self):
        self.assertEqual(self.get("/pace?km=5&seconds=1500", 200)["pace"], "5:00")

    def test_round_minute(self):
        self.assertEqual(app.pace("km=2&seconds=599")["pace"], "5:00")

    def test_invalid(self):
        for q in ["km=0", "km=nan", "km=inf", "km=5&km=1", "km=-2", "km=201", ""]:
            self.get("/pace?" + q + "&seconds=20", 400)
        self.get("/pace?km=2&seconds=1.5", 400)

    def test_demo_switch(self):
        with patch.dict(os.environ, DEMO_MODE="0"):
            self.get("/demo/failure", 404)
        with patch.dict(os.environ, DEMO_MODE="1"):
            self.get("/demo/failure", 503)

    def test_metrics(self):
        self.get("/unknown-user-input", 404)
        data = self.get("/metrics", 200)
        self.assertIn('pace_requests_total{route="other",status="404"}', data)
        self.assertNotIn("unknown-user-input", data)
        self.assertEqual(data, self.get("/metrics", 200))
