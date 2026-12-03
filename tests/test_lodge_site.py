"""A lodge phone shows a page of a wolt's own site in its tray: fetched from the lodge by the room, drawn sealed by the
phone. Against a stand-in lodge over real HTTP: what matters is what the room will and won't fetch."""
import http.server, importlib, os, sys, tempfile, threading, time, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class FakeLodge(http.server.BaseHTTPRequestHandler):
    asked = []

    def do_GET(self):
        FakeLodge.asked.append(self.path)
        if self.path == "/wolt/softie/site/trickle.css":  # a body that never ends, a little at a time
            self.send_response(200); self.send_header("Content-Type", "text/css"); self.end_headers()
            try:
                for _ in range(400):
                    self.wfile.write(b"a{}"); self.wfile.flush(); time.sleep(0.05)
            except OSError:
                pass
            return
        if self.path == "/wolt/softie/site/slowhead.css":  # headers that never finish, a little at a time
            try:
                self.wfile.write(b"HTTP/1.1 200 OK\r\n"); self.wfile.flush()
                for i in range(400):
                    self.wfile.write(f"X-Wait-{i}: 1\r\n".encode()); self.wfile.flush(); time.sleep(0.05)
            except OSError:
                pass
            return
        pages = {"/wolt/softie/site/index.html": ("text/html; charset=utf-8", b"<h1>front</h1>"),
                 "/wolt/softie/site/plans/a.html": ("text/html", b"<p>a plan</p>"),
                 "/wolt/softie/site/big.html": ("text/html", b"x" * 3_000_000),
                 "/wolt/softie/site/data.html": ("application/json", b"{}"),
                 "/wolt/softie/site/odd.html": ("application/xhtml+xml", b"<p>x</p>"),
                 "/wolt/softie/site/odd2.html": ("text/x-html-template", b"<p>x</p>"),
                 "/wolt/stranger/site/index.html": ("text/html", b"<p>not this phone's wolt</p>"),
                 "/wolt/stranger/site/secret.css": ("text/css", b"body{--secret:1}"),
                 "/wolt/softie/site/style.css": ("text/css", b"body{color:red}/*</style><script>x()</script>*/"),
                 "/wolt/softie/site/plans/local.css": ("text/css", b"p{margin:0}"),
                 "/wolt/softie/site/art/face.png": ("image/png", b"\x89PNG-bytes"),
                 "/wolt/softie/site/notcss.css": ("text/html", b"<p>pretending</p>"),
                 "/wolt/softie/site/huge.css": ("text/css", b"a" * 500_000),
                 "/wolt/softie/site/styled.html": ("text/html", b"""<link rel="stylesheet" href="style.css"><link rel='stylesheet' href='plans/local.css'>
<link rel="icon" href="art/face.png"><link rel="stylesheet" href="https://fonts.example/x.css">
<img alt="me" src="art/face.png" class="pixel"><img src="art/face.png"><img src="data:image/png;base64,AAAA"><img src="https://elsewhere.example/a.png"><p>hi</p>"""),
                 "/wolt/softie/site/plans/deep.html": ("text/html", b"""<link rel=stylesheet href=../style.css><link rel="stylesheet" href="local.css"><img src="../art/face.png">"""),
                 "/wolt/softie/site/many.html": ("text/html", b"<p>start</p>" + b'<img src="art/face.png">' * 60 + b"<p>end</p>"),
                 "/wolt/softie/site/sheets.html": ("text/html", ('<p>s</p>' + '<link rel="stylesheet" media="écran et (largeur)" href="style.css">' * 40 + '<p>e</p>').encode()),
                 "/wolt/softie/site/quoted.html": ("text/html", b"""<img title='look: src="art/other.png" really' alt="src=art/other.png" data-x=1 src="art/face.png" width=4><img SRC='art/face.png' src="art/other.png">"""),
                 "/wolt/softie/site/slow.html": ("text/html", b'<link rel="stylesheet" href="trickle.css"><link rel="stylesheet" href="slowhead.css"><link rel="stylesheet" href="style.css"><p>shown anyway</p>'),
                 "/wolt/softie/site/tricky.css": ("text/css", b'/* <img src="art/face.png"> <link rel="stylesheet" href="plans/local.css"> */ b{color:blue}'),
                 "/wolt/softie/site/looks.html": ("text/html", b"""<!-- <link rel="stylesheet" href="style.css"> --><script>var s = '<link rel="stylesheet" href="style.css"><img src="art/face.png">';</script>
<style>/* <img src="art/face.png"> */</style><a title='<img src="art/face.png">'>x</a><link rel="stylesheet" media="print and (min-width: 10px)" href="plans/local.css">
<link rel="stylesheet" href="tricky.css"><LINK REL="StyleSheet" HREF="plans/local.css"><img alt="a > b" src="art/face.png"><p>kept</p>"""),
                 "/wolt/softie/site/sneaky.html": ("text/html", b"""<link rel="stylesheet" href="../../stranger/site/secret.css"><link rel="stylesheet" href="/wolt/stranger/site/secret.css">
<link rel="stylesheet" href="..%2f..%2fstranger/site/secret.css"><link rel="stylesheet" href="//evil.example/x.css"><link rel="stylesheet" href="notcss.css">
<link rel="stylesheet" href="huge.css"><link rel="stylesheet" href="style.css?x=1#y"><img src="../../stranger/site/index.html"><img src="/static/x.png"><p>still here</p>""")}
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


    def test_a_pages_own_style_sheets_and_pictures_are_folded_into_the_copy(self):
        import base64
        html = self.r.wolt_site("softie", "styled.html")
        self.assertIn("<style>body{color:red}", html)
        self.assertIn("<style>p{margin:0}</style>", html)
        self.assertNotIn('href="style.css"', html)
        face = "data:image/png;base64," + base64.b64encode(b"\x89PNG-bytes").decode()
        self.assertEqual(html.count(face), 2)
        self.assertIn('alt="me"', html); self.assertIn('class="pixel"', html)  # the rest of the tag is kept
        self.assertIn('<link rel="icon" href="art/face.png">', html)  # not a style sheet: left as it is
        self.assertIn("data:image/png;base64,AAAA", html)
        self.assertNotIn("fonts.example/x.css", html)  # a sheet kept elsewhere is dropped: a sealed page couldn't load it
        self.assertIn("https://elsewhere.example/a.png", html)  # a picture kept elsewhere is left, and won't load
        self.assertEqual(FakeLodge.asked.count("/wolt/softie/site/art/face.png"), 1)  # fetched once, used twice
        self.assertIn("<p>hi</p>", html)

    def test_a_style_sheet_cant_close_its_own_tag(self):
        html = self.r.wolt_site("softie", "styled.html")
        self.assertNotIn("</style><script>x()", html)
        self.assertIn("<\\/style><script>x()<\\/script>", html)

    def test_files_are_found_from_where_the_page_is(self):
        html = self.r.wolt_site("softie", "plans/deep.html")
        self.assertIn("<style>body{color:red}", html)
        self.assertIn("<style>p{margin:0}</style>", html)
        self.assertIn("data:image/png;base64,", html)

    def test_nothing_from_outside_the_wolts_own_site_is_fetched_or_folded_in(self):
        html = self.r.wolt_site("softie", "sneaky.html")
        self.assertIn("<p>still here</p>", html)
        self.assertNotIn("--secret", html)
        self.assertNotIn("pretending", html)  # named .css, but not a style sheet
        self.assertNotIn("a" * 1000, html)  # too big to fold in
        self.assertIn("<style>body{color:red}", html)  # a query or a fragment on a name is dropped, the file is still the site's own
        asked = [a for a in FakeLodge.asked if "stranger" in a or "static" in a or "evil" in a or "%" in a or ".." in a]
        self.assertEqual(asked, [])

    def test_only_real_elements_are_touched(self):
        html = self.r.wolt_site("softie", "looks.html")
        self.assertIn('<!-- <link rel="stylesheet" href="style.css"> -->', html)  # a comment stays a comment
        self.assertIn("""var s = '<link rel="stylesheet" href="style.css"><img src="art/face.png">';""", html)  # a script's words stay its words
        self.assertIn('<style>/* <img src="art/face.png"> */</style>', html)
        self.assertIn("""<a title='<img src="art/face.png">'>x</a>""", html)
        self.assertNotIn("body{color:red}", html)  # style.css was only ever named in a comment and a string
        self.assertIn('<style media="print and (min-width: 10px)">p{margin:0}</style>', html)  # the sheet's condition goes with it
        self.assertEqual(html.count("p{margin:0}"), 2)  # and a tag in capitals is a tag
        self.assertIn('/* <img src="art/face.png"> <link rel="stylesheet" href="plans/local.css"> */ b{color:blue}', html)  # what a sheet says is never read as the page's tags
        self.assertEqual(html.count("data:image/png;base64,"), 1)
        self.assertIn('alt="a > b"', html)
        self.assertIn("<p>kept</p>", html)

    def test_the_whole_copy_has_one_limit_and_every_use_counts(self):
        whole = self.r.wolt_site("softie", "many.html")
        self.assertEqual(whole.count("data:image/png;base64,"), 60)  # there is room: every use is folded in
        plain = len(b"<p>start</p>" + b'<img src="art/face.png">' * 60 + b"<p>end</p>")
        self.r.SITE_COPY = plain + 300  # room for a few more bytes than the page itself
        tight = self.r.wolt_site("softie", "many.html")
        self.assertLessEqual(len(tight.encode()), self.r.SITE_COPY)
        self.assertGreater(tight.count("data:image/png;base64,"), 0)
        self.assertLess(tight.count("data:image/png;base64,"), 60)
        self.assertEqual(tight.count("<img "), 60)  # what didn't fit is left as the page wrote it
        self.assertTrue(tight.startswith("<p>start</p>") and tight.endswith("<p>end</p>"))
        self.assertEqual(FakeLodge.asked.count("/wolt/softie/site/art/face.png"), 2)  # once per look, however many uses

    def test_a_file_is_made_ready_once_and_the_limit_is_in_bytes(self):
        made = {"sheet": 0, "uri": 0}
        sheet, uri = self.r.site_sheet, self.r.site_uri
        self.r.site_sheet = lambda *a: (made.__setitem__("sheet", made["sheet"] + 1), sheet(*a))[1]
        self.r.site_uri = lambda *a: (made.__setitem__("uri", made["uri"] + 1), uri(*a))[1]
        whole = self.r.wolt_site("softie", "sheets.html")
        self.assertEqual(whole.count("body{color:red}"), 40)
        self.assertEqual(made["sheet"], 1)  # forty uses, turned into page text once
        self.assertIn('<style media="écran et (largeur)">', whole)
        self.r.wolt_site("softie", "many.html")
        self.assertEqual(made["uri"], 1)  # sixty uses of one picture, made into an address once
        page = ('<p>s</p>' + '<link rel="stylesheet" media="écran et (largeur)" href="style.css">' * 40 + '<p>e</p>').encode()
        made["sheet"] = 0
        self.r.SITE_COPY = len(page) + 150  # a little room, counted in bytes: the media words are longer in bytes than in letters
        tight = self.r.wolt_site("softie", "sheets.html")
        self.assertLessEqual(len(tight.encode()), self.r.SITE_COPY)
        self.assertLess(tight.count("body{color:red}"), 40)
        self.assertLessEqual(made["sheet"], 1)  # and out of room is not a reason to do the work again
        self.r.SITE_COPY = len(page)  # no room at all
        made["sheet"] = 0
        none = self.r.wolt_site("softie", "sheets.html")
        self.assertLessEqual(len(none.encode()), self.r.SITE_COPY)
        self.assertLessEqual(made["sheet"], 1)

    def test_the_real_src_is_the_one_replaced_whatever_the_other_attributes_say(self):
        import base64
        html = self.r.wolt_site("softie", "quoted.html")
        face = "data:image/png;base64," + base64.b64encode(b"\x89PNG-bytes").decode()
        self.assertIn(f"""<img title='look: src="art/other.png" really' alt="src=art/other.png" data-x=1 src="{face}" width=4>""", html)
        self.assertIn(f"""<img SRC="{face}" src="art/other.png">""", html)  # the first of a repeated attribute is the one a browser uses
        self.assertNotIn("/wolt/softie/site/art/other.png", FakeLodge.asked)
        at = self.r.attr_span
        self.assertEqual(at('<img a="src=x" src=y>', "src"), (19, 20))
        self.assertIsNone(at('<img a="src=x">', "src"))
        self.assertIsNone(at("<img src>", "src"))

    def test_the_whole_page_has_one_deadline_headers_and_slow_bodies_included(self):
        self.r.SITE_TIME = 1.5
        began = time.monotonic()
        html = self.r.wolt_site("softie", "slow.html")
        took = time.monotonic() - began
        self.assertLess(took, 3.0, took)  # two senders that never finish, and the room is back on time
        self.assertIn("<p>shown anyway</p>", html)
        self.assertNotIn("a{}a{}", html)  # nothing half-read is folded in

    def test_reading_stops_at_the_deadline_and_at_the_size(self):
        now = [0.0]
        def drip(n):
            now[0] += 1.0
            return b"x" * 10
        self.assertIsNone(self.r.read_until(drip, 10_000, until=5.0, clock=lambda: now[0]))  # still coming when the time is up
        self.assertEqual(now[0], 6.0)  # and it stopped asking then
        pieces = [b"ab", b"cd", b""]
        self.assertEqual(self.r.read_until(lambda n: pieces.pop(0), 100, until=1.0, clock=lambda: 0.0), b"abcd")
        self.assertIsNone(self.r.read_until(lambda n: b"x" * n, 100, until=1.0, clock=lambda: 0.0))  # more than allowed

    def test_where_a_file_is_is_worked_out_here(self):
        at = self.r.site_path
        self.assertEqual(at("index.html", "style.css"), "style.css")
        self.assertEqual(at("plans/a.html", "../style.css"), "style.css")
        self.assertEqual(at("plans/a.html", "./x/y.png"), "plans/x/y.png")
        self.assertEqual(at("a.html", "s.css?v=3#top"), "s.css")
        for bad in ("../x.css", "../../x.css", "/x.css", "//h/x.css", "https://h/x.css", "http:x.css", "javascript:x", "data:text/css,a", "x%2e.css", "a\\b.css", ".hidden.css", "", " ", "#top", "?x", "a b.css", "x" * 400):
            self.assertIsNone(at("a.html" if bad == "../x.css" else "plans/a.html", bad), bad)
        self.assertEqual(at("plans/a.html", "plans/../../x.css"), "x.css")  # up and down again, still inside the site


if __name__ == "__main__":
    unittest.main()
