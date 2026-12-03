from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from unittest import TestCase

from foundation_r import GoldClient


class ContractHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.calls.append((self.path, self.headers.get("Authorization")))
        if self.path == "/v1/releases/latest":
            self.send_json({"release_snapshot_id": "9007199254740993"})
        elif self.path.startswith("/v1/gold/"):
            if self.server.busy:
                self.server.busy = False
                self.send_json({"error": "GOLD_BUSY"}, 503, Retry_After="0")
                return
            self.send_json({"table": "gold.factory_daily_production", "release_snapshot_id": "9007199254740993", "rows": []})
        else:
            self.send_json({}, 302, Location="/not-allowed")

    def send_json(self, value, status=200, **headers):
        self.send_response(status)
        for name, content in headers.items():
            self.send_header(name.replace("_", "-"), content)
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    def log_message(self, *_args):
        pass


class FoundationRContract(TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), ContractHandler)
        self.server.calls = []
        self.server.busy = False
        listener = Thread(target=self.server.serve_forever, daemon=True)
        listener.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.client = GoldClient(f"http://127.0.0.1:{self.server.server_port}", "test-reader")

    def test_preserves_generation_and_retries_busy_read(self):
        self.server.busy = True
        result = self.client.gold("factory_daily_production", factory_id="east", limit=2)
        self.assertEqual(result["release_snapshot_id"], "9007199254740993")
        self.assertEqual(len(self.server.calls), 3)
        self.assertEqual(self.server.calls[1], self.server.calls[2])
        self.assertIn("limit=2&factory_id=east", self.server.calls[1][0])

    def test_does_not_follow_redirects(self):
        with self.assertRaisesRegex(ValueError, "HTTP 302"):
            self.client.products()
        self.assertEqual(self.server.calls, [("/v1/data-products", "Bearer test-reader")])

    def test_rejects_arbitrary_dataset_before_connecting(self):
        with self.assertRaisesRegex(ValueError, "supported Gold"):
            self.client.gold("../run")
        self.assertEqual(self.server.calls, [])
