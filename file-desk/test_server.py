import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

import server


class DeskTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root = base / "资料"
        self.root.mkdir()
        self.path = self.root / "draft.txt"
        self.path.write_text("demo")
        (self.root / "demo.py").touch()
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").touch()
        self.store = base / "db"
        server.configure([self.root], self.store)
        server.scan()
        self.http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.addCleanup(self.http.server_close)
        self.addCleanup(self.http.shutdown)
        threading.Thread(
            target=self.http.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        ).start()

    def call(self, url, body=None, expected=200, **headers):
        client = http.client.HTTPConnection(
            "127.0.0.1", self.http.server_port, timeout=3
        )
        self.addCleanup(client.close)
        headers["Content-Type"] = "application/json"
        client.request(
            "GET" if body is None else "POST",
            url,
            None if body is None else json.dumps(body),
            headers,
        )
        response = client.getresponse()
        self.assertEqual(response.status, expected)
        return json.loads(response.read())

    def test_board_totals_exceed_preview(self):
        (self.root / "third.txt").write_bytes(b"abc")
        server.scan()
        project = self.call("/api/board")["projects"][0]
        self.assertEqual((project["count"], project["bytes"]), (3, 7))
        self.assertEqual(len(project["recent"]), 2)

    def test_filters(self):
        self.assertEqual(self.call("/api/board")["projects"][0]["count"], 2)
        self.assertEqual(self.call("/api/files?type=docs&q=DRAFT")["total"], 1)
        self.assertEqual(self.call("/api/files?type=code&q=draft")["total"], 0)
        self.call("/api/files?offset=bad", expected=400)

    def test_favorite_and_rescan(self):
        self.call("/api/favorite", dict(path=str(self.path), value=True))
        self.assertEqual(self.call("/api/files?favorite=1")["total"], 1)
        self.path.unlink()
        server.scan()
        self.assertEqual(self.call("/api/files?favorite=1")["total"], 0)

    def test_request_boundaries(self):
        self.call("/api/files", expected=403, Host="invalid.example")
        self.call(
            "/api/notes", dict(body="ignored"), 403, Origin="https://invalid.example"
        )
        self.call("/api/reveal", dict(path="outside"), 400)
        self.assertEqual(self.call("/api/notes"), [])

    def test_isolation(self):
        self.call("/api/notes", dict(body="private"))
        self.assertEqual(self.call("/api/notes")[0]["body"], "private")
        other = self.root.parent / "other"
        other.mkdir()
        server.configure([other], self.store)
        self.assertEqual(self.call("/api/notes"), [])
        self.assertEqual(self.call("/api/files")["total"], 0)

    def test_invalid_roots(self):
        with self.assertRaises(ValueError):
            server.configure([self.root, self.root / ".git"], self.store)
        with self.assertRaises(ValueError):
            server.configure([self.root], self.root / "state")
