"""A lodge phone may show its host their own wolts' sites as the lodge does: trusted, framed from the lodge's own address.
What must hold for that: only the host's page is opened that far, only to the one address its owner wrote down, sealed
pages get a wrapper that still frames nothing, and any other room or reader gets the page locked as built."""
import http.client, importlib, json, os, sys, tempfile, threading, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ME, OTHER = "me@example.com", "other@example.com"


class LodgeTrust(unittest.TestCase):
    def room(self, lodge=True, url="https://lodge.example.com", own="https://phone.example.com"):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        keys = ("SHELLPHONE_DATA", "SHELLPHONE_LODGE", "SHELLPHONE_LODGE_URL", "SHELLPHONE_LODGE_API", "SHELLPHONE_URL", "SHELLPHONE_ACCESS_TEAM", "SHELLPHONE_ACCESS_AUD")
        old = {k: os.environ.get(k) for k in keys}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in old.items()])
        for k in keys:
            os.environ.pop(k, None)
        os.environ.update(SHELLPHONE_DATA=d.name, SHELLPHONE_LODGE_API="http://127.0.0.1:9", SHELLPHONE_ACCESS_TEAM="t.cloudflareaccess.com", SHELLPHONE_ACCESS_AUD="a" * 64)
        if lodge:
            os.environ["SHELLPHONE_LODGE"] = "1"
        if url:
            os.environ["SHELLPHONE_LODGE_URL"] = url
        if own:
            os.environ["SHELLPHONE_URL"] = own
        import room
        r = importlib.reload(room)
        self.addCleanup(lambda: setattr(r, "CON", None))
        r.access_email = lambda token: token  # the signed login, stood in for: the token is the email
        r.notify = lambda *a, **kw: None
        with r.tx() as c:
            c.execute("insert into people (email, name, color) values (?, 'Me', '#000')", (ME,))  # the first on the list: the host
            c.execute("insert into people (email, name, color) values (?, 'Other', '#111')", (OTHER,))
        server = r.http.server.ThreadingHTTPServer(("127.0.0.1", 0), r.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        self.port = server.server_address[1]
        return r

    def get(self, path, who=""):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Host": "phone.example.com", **({"Cf-Access-Jwt-Assertion": who} if who else {})})
        r = c.getresponse()
        out = r.status, dict(r.getheaders()), r.read().decode(errors="replace")
        c.close()
        return out

    def lock(self, page):
        return page.split('http-equiv="Content-Security-Policy" content="', 1)[1].split('"', 1)[0]

    def test_the_hosts_page_may_frame_the_lodge_and_itself_and_nothing_else(self):
        self.room()
        status, _, page = self.get("/", ME)
        self.assertEqual((status, self.lock(page)), (200, "frame-src 'self' https://lodge.example.com"))

    def test_anyone_else_on_the_list_gets_the_page_locked_as_built(self):
        self.room()
        status, _, page = self.get("/", OTHER)
        self.assertEqual((status, self.lock(page)), (200, "frame-src 'none'"))
        self.assertNotIn("lodge.example.com", page)  # and isn't told where the lodge is

    def test_a_room_that_is_no_lodge_phone_stays_locked_whatever_is_written_down(self):
        self.room(lodge=False)
        status, _, page = self.get("/", ME)
        self.assertEqual((status, self.lock(page)), (200, "frame-src 'none'"))
        self.assertEqual(self.get("/sealed.html", ME)[0], 404)

    def test_a_lodge_phone_with_no_address_written_down_stays_locked(self):
        self.room(url="")
        self.assertEqual(self.lock(self.get("/", ME)[2]), "frame-src 'none'")
        self.assertEqual(self.get("/sealed.html", ME)[0], 404)
        self.assertNotIn("lodge_url", json.loads(self.get("/api/state", ME)[2]))

    def test_only_a_plain_https_address_with_a_real_name_is_taken(self):
        for bad in ("http://lodge.example.com", "https://lodge.example.com/x", "https://u:p@lodge.example.com", "https://*.example.com",
                    "https://lodge.example.com https://evil.example", "https://lodge.example.com;script-src *", 'https://lodge.example.com"', "https://LODGE.example.com",
                    "https://lodge.example.com:0", "https://lodge.example.com:70000", "https://lodge.example.com:abc", "https://localhost", "https://-bad.example.com",
                    "https://lodge..example.com", "https://127.0.0.1", "https://lodge.example.0x7f", "https://lodge.example.123", "https://0x7f.0.0.1", "https://2130706433",
                    "https://lodge.example.c0m", "https://lodge.example.x", "https://[::1]", "https://lodge.example.com.", "javascript:alert(1)", "*", "'self'", "https://"):
            r = self.room(url=bad)
            self.assertEqual(r.lodge_origin(), "", bad)
            self.assertEqual(self.lock(self.get("/", ME)[2]), "frame-src 'none'", bad)
        self.assertEqual(self.room(url="https://lodge.example.com:8443").lodge_origin(), "https://lodge.example.com:8443")
        self.assertEqual(self.room(url="https://lodge.example.com/").lodge_origin(), "https://lodge.example.com")  # a closing slash is no path
        self.assertEqual(self.room(url="https://my-lodge.example.xn--p1ai").lodge_origin(), "https://my-lodge.example.xn--p1ai")

    def test_the_phones_own_address_is_never_the_one_it_may_frame(self):
        for same in ("https://phone.example.com", "https://phone.example.com:443"):
            r = self.room(url=same, own="https://phone.example.com")
            self.assertEqual(r.lodge_origin(), "", same)
        for odd in ("https://phone.example.com:port", "https://[bad", "http://[::1"):  # the phone's own address written so it can't be read: nothing is framed, and nothing breaks
            r = self.room(url="https://lodge.example.com", own=odd)
            self.assertEqual(r.lodge_origin(), "", odd)
            self.assertEqual(self.get("/", ME)[0], 200, odd)

    def test_the_wrapper_is_the_hosts_and_frames_nothing(self):
        r = self.room()
        status, head, doc = self.get("/sealed.html", ME)
        self.assertEqual(status, 200)
        policy = head["Content-Security-Policy"]
        for part in ("default-src 'none'", "frame-src 'none'", "frame-ancestors 'self'", "base-uri 'none'", "form-action 'none'", "img-src data: blob:", "media-src data: blob:", "font-src data:"):
            self.assertIn(part, policy)
        self.assertNotRegex(policy, r"https?:|\*|connect-src")  # nothing from any address, and no way to call out
        page_policy = (r.HERE / "web" / "src" / "pages.js").read_text().split('export const POLICY = "', 1)[1].split('"', 1)[0]
        for part in page_policy.split("; "):  # whatever a sealed page's own policy allows, the wrapper it lives in allows too: a frame can't allow more than what made it
            self.assertIn(part, policy, part)
        self.assertNotIn("lodge.example.com", policy + doc)
        self.assertIn('setAttribute("sandbox", "allow-scripts")', doc)  # the sealed page gets scripts and nothing else: no origin of its own
        self.assertNotIn("allow-same-origin", doc)
        self.assertEqual(self.get("/sealed.html", OTHER)[0], 404)
        self.assertNotEqual(self.get("/sealed.html")[0], 200)

    def test_only_the_host_is_told_the_lodges_address(self):
        self.room()
        self.assertEqual(json.loads(self.get("/api/state", ME)[2]).get("lodge_url"), "https://lodge.example.com")
        self.assertNotIn("lodge_url", json.loads(self.get("/api/state", OTHER)[2]))

    def test_a_page_that_isnt_the_one_this_was_written_for_stays_as_it_is(self):
        r = self.room()
        built = (r.HERE / "dist" / "index.html").read_text()
        self.assertEqual(built.count("content=\"frame-src 'none'\""), 1)  # the built page carries the lock exactly once: what the swap relies on
        self.assertEqual(r.page_html("").decode().count("frame-src 'none'"), 1)


if __name__ == "__main__":
    unittest.main()
