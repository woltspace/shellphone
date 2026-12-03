"""A lodge phone shows a wolt's site beside its chat, from the lodge's own address. The page may frame that one address
and nothing else, and only a lodge phone's page is opened that far: every other room keeps frame-src 'none'."""
import importlib, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class LodgeSite(unittest.TestCase):
    def room(self, lodge=True, url=""):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        keys = ("SHELLPHONE_DATA", "SHELLPHONE_LODGE", "SHELLPHONE_LODGE_URL", "SHELLPHONE_LODGE_API")
        old = {k: os.environ.get(k) for k in keys}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v) for k, v in old.items()])
        for k in keys:
            os.environ.pop(k, None)
        os.environ.update(SHELLPHONE_DATA=d.name, SHELLPHONE_LODGE_API="http://127.0.0.1:9")  # a lodge that never answers
        if lodge:
            os.environ["SHELLPHONE_LODGE"] = "1"
        if url:
            os.environ["SHELLPHONE_LODGE_URL"] = url
        import room
        r = importlib.reload(room)
        self.addCleanup(lambda: setattr(r, "CON", None))
        return r

    def policy(self, r):
        page = r.page_html().decode()
        return page.split('http-equiv="Content-Security-Policy" content="', 1)[1].split('"', 1)[0]

    def test_a_lodge_phone_may_frame_its_lodge_and_only_that(self):
        r = self.room(url="https://lodge.example.com")
        self.assertEqual(self.policy(r), "frame-src https://lodge.example.com")

    def test_a_lodge_on_this_computer_counts_too(self):
        for here in ("http://127.0.0.1:7777", "http://localhost:7777"):
            r = self.room(url=here)
            self.assertEqual(self.policy(r), "frame-src " + here)
        for elsewhere in ("http://192.168.1.5:7777", "http://lodge.example.com", "http://127.0.0.1.evil.example", "http://localhost.evil.example:7777"):
            r = self.room(url=elsewhere)
            self.assertEqual(self.policy(r), "frame-src 'none'", elsewhere)

    def test_any_other_room_keeps_the_lock(self):
        r = self.room(lodge=False, url="https://lodge.example.com")
        self.assertEqual(self.policy(r), "frame-src 'none'")

    def test_a_lodge_with_no_address_keeps_the_lock(self):
        r = self.room()  # no address given, and the lodge doesn't answer
        self.assertEqual(r.lodge_base(), "")
        self.assertEqual(self.policy(r), "frame-src 'none'")

    def test_only_a_plain_https_address_is_taken(self):
        for bad in ("https://lodge.example.com/path", "https://lodge.example.com https://evil.example",
                    "https://*.example.com", "https://lodge.example.com;script-src *", 'https://lodge.example.com"', "https://LODGE.example.com", "javascript:alert(1)", "*"):
            r = self.room(url=bad)
            self.assertEqual(r.lodge_base(), "", bad)
            self.assertEqual(self.policy(r), "frame-src 'none'", bad)

    def test_what_the_lodge_says_is_checked_the_same_way(self):
        r = self.room()
        import io, json
        for said, want in (("https://lodge.example.com", "https://lodge.example.com"), ("https://lodge.example.com/", "https://lodge.example.com"), ("https://a.example https://b.example", ""), ("", "")):
            r._lodge_base.update(at=0.0, url="")
            r.urllib.request.urlopen = lambda *a, said=said, **kw: io.BytesIO(json.dumps({"mode": "named", "url": said}).encode())
            self.assertEqual(r.lodge_base(), want, said)
        importlib.reload(r.urllib.request)


if __name__ == "__main__":
    unittest.main()
