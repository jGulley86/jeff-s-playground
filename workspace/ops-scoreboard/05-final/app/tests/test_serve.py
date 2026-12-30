"""serve.py: the local read-only viewer. Uses a temp root and a port chosen by the system."""
import http.client
import http.server
import os
import shutil
import tempfile
import threading
import unittest

from helpers import APP  # noqa: F401  (puts the app folder on sys.path)

import serve  # noqa: E402


class RedirectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix="scoreboard-serve-test-")
        os.makedirs(os.path.join(cls.root, "data"))
        with open(os.path.join(cls.root, "data", "latest.json"), "w", encoding="utf-8") as fh:
            fh.write("{}")
        handler = serve.make_handler(cls.root)
        handler.log_message = lambda *a, **k: None
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.root, ignore_errors=True)

    def get(self, path, method="GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path)
            resp = conn.getresponse()
            body = resp.read()
            return resp.status, resp.getheader("Location"), body
        finally:
            conn.close()

    def test_redirect_to_the_site_keeps_the_query_string(self):
        # second verification, minor defect: /?today=... lost its query on the way to /site/
        self.assertEqual(self.get("/?today=2027-01-05")[:2], (302, "/site/?today=2027-01-05"))
        self.assertEqual(self.get("/site?today=2027-01-05")[:2], (302, "/site/?today=2027-01-05"))
        self.assertEqual(self.get("/?today=2027-01-05&x=a%20b")[:2], (302, "/site/?today=2027-01-05&x=a%20b"))
        self.assertEqual(self.get("/?today=2027-01-05", "HEAD")[:2], (302, "/site/?today=2027-01-05"))

    def test_redirect_without_a_query_is_unchanged(self):
        self.assertEqual(self.get("/")[:2], (302, "/site/"))
        self.assertEqual(self.get("/site")[:2], (302, "/site/"))
        self.assertEqual(self.get("/?")[:2], (302, "/site/"))

    def test_the_page_itself_is_served_with_or_without_a_query_and_nothing_else_is(self):
        status, _, body = self.get("/site/?today=2027-01-05")
        self.assertEqual(status, 200)
        self.assertIn(b"<html", body.lower())
        self.assertEqual(self.get("/site/")[0], 200)
        self.assertEqual(self.get("/data/latest.json")[0], 200)
        self.assertEqual(self.get("/metrics.yaml")[0], 404)
        self.assertEqual(self.get("/site/../serve.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
