"""A lodge phone shows a page of a wolt's own site in its tray: fetched from the lodge by the room, drawn sealed by the
phone. Against a stand-in lodge over real HTTP: what matters is what the room will and won't fetch."""
import http.server, importlib, os, sys, tempfile, threading, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class FakeLodge(http.server.BaseHTTPRequestHandler):
    asked = []

    def do_GET(self):
        FakeLodge.asked.append(self.path)
        pages = {"/wolt/softie/site/index.html": ("text/html; charset=utf-8", b"<h1>front</h1>"),
                 "/wolt/softie/site/plans/a.html": ("text/html", b"<p>a plan</p>"),
                 "/wolt/softie/site/big.html": ("text/html", b"x" * 3_000_000),
                 "/wolt/softie/site/data.html": ("application/json", b"{}"),
                 "/wolt/softie/site/odd.html": ("application/xhtml+xml", b"<p>x</p>"),
                 "/wolt/softie/site/odd2.html": ("text/x-html-template", b"<p>x</p>"),
                 "/wolt/stranger/site/index.html": ("text/html", b"<p>not this phone's wolt</p>")}
        if self.path == "/wolt/softie/site/away.html":
            self.send_response(302); self.send_header("Location", "/wolt/stranger/site/index.html"); self.end_headers(); return
        kind, body = pages.get(self.path, ("text/plain", b"no"))
        self.send_response(200 if self.path in pages else 404)
        self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:  # the room stops reading a page that is too big
            pass

    def log_message(self, *a):
        pass


class LodgeSite(unittest.TestCase):
    def setUp(self):
        self.lodge = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeLodge)
        threading.Thread(target=self.lodge.serve_forever, daemon=True).start()
        self.addCleanup(self.lodge.server_close); self.addCleanup(self.lodge.shutdown)
        FakeLodge.asked.clear()
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        keys = ("SHELLPHONE_DATA", "SHELLPHONE_LODGE", "SHELLPHONE_LODGE_API")
        old = {k: os.environ.get(k) for k in keys}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in old.items()])
        os.environ.update(SHELLPHONE_DATA=d.name, SHELLPHONE_LODGE="1", SHELLPHONE_LODGE_API=f"http://127.0.0.1:{self.lodge.server_address[1]}")
        import room
        self.r = r = importlib.reload(room)
        self.addCleanup(lambda: setattr(r, "CON", None))
        with r.tx() as c:
            c.execute("insert into people (email, name, color) values ('me@example.com', 'Me', '#000')")
            c.execute("insert into wolts (wolt, key_hash, owner) values ('softie', 'h', 'me@example.com')")

    def test_the_front_page_when_none_is_named_and_a_page_by_name(self):
        self.assertEqual(self.r.wolt_site("softie"), "<h1>front</h1>")
        self.assertEqual(self.r.wolt_site("softie", "plans/a.html"), "<p>a plan</p>")

    def test_only_a_wolt_of_this_phone(self):
        self.assertIsNone(self.r.wolt_site("stranger"))
        self.assertIsNone(self.r.wolt_site(""))
        self.assertEqual(FakeLodge.asked, [])  # nothing was even asked of the lodge

    def test_a_name_that_could_walk_somewhere_else_is_never_asked_for(self):
        for bad in ("../../stranger/site/index.html", "..%2f..%2fstranger/site/index.html", "/etc/passwd", "plans/../../x.html", ".hidden.html", "a.html?x=1", "a.html#x",
                    "a.txt", "a", "plans/", "a b.html", "http://evil.example/a.html", "//evil.example/a.html", "a\\b.html", "a.html\n", "x" * 300 + ".html", "a/b/c/d/e/f/g/h.html"):
            self.assertIsNone(self.r.wolt_site("softie", bad), bad)
        self.assertEqual(FakeLodge.asked, [])
        for bad in ("softie/../stranger", "soft ie", "softie?x", "softie#x", "softie/"):
            self.assertIsNone(self.r.wolt_site(bad), bad)
        self.assertEqual(FakeLodge.asked, [])

    def test_the_lodges_own_answer_or_none(self):
        self.assertIsNone(self.r.wolt_site("softie", "away.html"))  # a redirect is not followed, wherever it points
        self.assertNotIn("/wolt/stranger/site/index.html", FakeLodge.asked)
        self.assertIsNone(self.r.wolt_site("softie", "missing.html"))
        self.assertIsNone(self.r.wolt_site("softie", "data.html"))  # not a page
        self.assertIsNone(self.r.wolt_site("softie", "odd.html"))  # nor anything that only has "html" in its type's name
        self.assertIsNone(self.r.wolt_site("softie", "odd2.html"))
        self.assertIsNone(self.r.wolt_site("softie", "big.html"))  # more than a page may hold


if __name__ == "__main__":
    unittest.main()
