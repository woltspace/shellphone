"""A lodge phone's local door: on the lodge's own computer it opens with no Cloudflare at all, for whoever holds a login
that a one-time code left in their browser. Over real HTTP against a running room, because what matters here is what a
call can and can't claim about itself."""
import http.client, json, os, socket, subprocess, sys, tempfile, time, unittest
from pathlib import Path

ROOM = str(Path(__file__).resolve().parent.parent / "room.py")
ME = "me@example.com"


class LodgeDoor(unittest.TestCase):
    ACCESS = {}

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        keep = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "TMPDIR", "SYSTEMROOT")}
        self.env = {**keep, "SHELLPHONE_DATA": d.name, "SHELLPHONE_LODGE": "1", "SHELLPHONE_LODGE_API": "http://127.0.0.1:9", "SHELLPHONE_REF": "main", **self.ACCESS}
        self.room("add-person", ME, "Me")
        self.proc = subprocess.Popen([sys.executable, ROOM, "serve", "--port", str(self.port)], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(self.stop)
        for _ in range(200):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                break
            except OSError:
                if self.proc.poll() is not None:
                    self.fail("the room didn't start: " + (self.proc.stdout.read() or ""))
                time.sleep(0.1)
        else:
            self.fail("the room didn't start in time")

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc.stdout.close()

    def room(self, *args):
        got = subprocess.run([sys.executable, ROOM, *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr)
        return got.stdout.strip()

    def ask(self, path, method="GET", body=None, cookie="", host=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": host or f"127.0.0.1:{self.port}", **({"Cookie": cookie} if cookie else {}), **{k.replace("_", "-"): v for k, v in headers.items()}}
        data = json.dumps(body).encode() if body is not None else None
        if data:
            h["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = r.status, dict(r.getheaders()), r.read().decode(errors="replace")
        c.close()
        return out

    def login(self):
        status, head, _ = self.ask("/?k=" + self.room("door-code", ME))
        self.assertEqual(status, 303)
        return head["Set-Cookie"].split(";")[0]

    def test_it_starts_with_no_cloudflare_and_knows_nobody(self):
        status, _, text = self.ask("/")
        self.assertEqual(status, 403)
        self.assertIn("lodgephone open", text)
        self.assertEqual(self.ask("/api/state")[0], 403)

    def test_a_code_leaves_a_login_and_the_login_opens_the_phone(self):
        cookie = self.login()
        self.assertRegex(cookie, rf"^lp{self.port}=")
        status, _, page = self.ask("/", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertIn("<div id=\"root\">", page)
        status, _, state = self.ask("/api/state", cookie=cookie)
        self.assertEqual((status, json.loads(state)["me"], json.loads(state)["lodge"]), (200, ME, True))

    def test_the_cookie_is_this_pages_alone(self):
        status, head, _ = self.ask("/?k=" + self.room("door-code", ME))
        flags = [f.strip().lower() for f in head["Set-Cookie"].split(";")[1:]]
        self.assertIn("httponly", flags)
        self.assertIn("samesite=strict", flags)
        self.assertEqual((status, head["Location"]), (303, "/"))  # the code leaves the address bar

    def test_a_code_works_once(self):
        code = self.room("door-code", ME)
        self.assertEqual(self.ask("/?k=" + code)[0], 303)
        status, _, text = self.ask("/?k=" + code)
        self.assertEqual(status, 403)
        self.assertIn("already used", text)

    def test_a_new_code_ends_the_one_before_it(self):
        old, new = self.room("door-code", ME), self.room("door-code", ME)
        self.assertEqual(self.ask("/?k=" + old)[0], 403)
        self.assertEqual(self.ask("/?k=" + new)[0], 303)

    def test_a_made_up_code_or_login_is_nobody(self):
        self.assertEqual(self.ask("/?k=" + "x" * 32)[0], 403)
        self.assertEqual(self.ask("/api/state", cookie=f"lp{self.port}=" + "x" * 43)[0], 403)

    def test_a_code_for_someone_not_on_the_list_is_never_made(self):
        got = subprocess.run([sys.executable, ROOM, "door-code", "stranger@example.com"], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(got.returncode, 0)

    def test_no_header_is_identity(self):
        for claim in ({"Cf_Access_Authenticated_User_Email": ME}, {"X_Forwarded_User": ME}, {"Cf_Access_Jwt_Assertion": "a.b.c"}):
            self.assertEqual(self.ask("/api/state", **claim)[0], 403, claim)

    def test_a_call_passed_on_by_a_proxy_is_not_at_home_even_with_a_good_login(self):
        """The lodge passes outside calls on from this computer, under this computer's name: only what a proxy adds tells."""
        cookie = self.login()
        for mark in ({"Cf_Connecting_Ip": "203.0.113.9"}, {"Cf_Ray": "abc"}, {"X_Forwarded_For": "203.0.113.9"}, {"Forwarded": "for=203.0.113.9"}, {"Via": "1.1 x"}, {"X_Real_Ip": "203.0.113.9"}, {"Cf_Access_Jwt_Assertion": "a.b.c"}):
            self.assertEqual(self.ask("/api/state", cookie=cookie, **mark)[0], 403, mark)
            code = self.room("door-code", ME)
            self.assertEqual(self.ask("/?k=" + code, **mark)[0], 403, mark)  # nor can a code be traded in from outside
        status, _, text = self.ask("/", Cf_Ray="abc")
        self.assertEqual(status, 403)
        self.assertIn("lodgephone share", text)

    def test_another_name_for_this_computer_is_not_home(self):
        cookie = self.login()
        for name in ("evil.example", f"evil.example:{self.port}", f"lodgephone.localhost:{self.port}"):
            self.assertEqual(self.ask("/api/state", cookie=cookie, host=name)[0], 403, name)

    def test_only_the_phones_own_page_can_post(self):
        cookie = self.login()
        mine = f"http://127.0.0.1:{self.port}"
        say = {"text": "hello", "cid": "c1"}
        self.assertEqual(self.ask("/api/messages", "POST", say, cookie=cookie, Origin="https://evil.example")[0], 403)
        self.assertEqual(self.ask("/api/messages", "POST", say, cookie=cookie, Origin=mine, Sec_Fetch_Site="cross-site")[0], 403)
        self.assertEqual(self.ask("/api/messages", "POST", say, cookie=cookie)[0], 403)  # no Origin at all: not a page
        self.assertEqual(self.ask("/api/messages", "POST", say, cookie=cookie, Origin=mine)[0], 200)

    def test_signing_out_ends_every_login(self):
        cookie = self.login()
        self.room("door-sign-out")
        self.assertEqual(self.ask("/api/state", cookie=cookie)[0], 403)


class LodgeDoorWithCloudflare(LodgeDoor):
    """With the signed-login door switched on as well: home still opens with a local login, and a call from outside
    gets the signed-login door, where a made-up signature is nobody."""
    ACCESS = {"SHELLPHONE_ACCESS_TEAM": "team.cloudflareaccess.com", "SHELLPHONE_ACCESS_AUD": "a" * 64, "SHELLPHONE_URL": "https://lodgephone.example.com"}

    def test_from_outside_a_local_login_counts_for_nothing_and_a_bad_signature_is_nobody(self):
        cookie = self.login()
        self.assertEqual(self.ask("/api/state", cookie=cookie, Cf_Ray="abc", Cf_Access_Jwt_Assertion="a.b.c")[0], 403)

    def test_a_call_passed_on_by_a_proxy_is_not_at_home_even_with_a_good_login(self):
        cookie = self.login()
        for mark in ({"Cf_Connecting_Ip": "203.0.113.9"}, {"X_Forwarded_For": "203.0.113.9"}):
            self.assertEqual(self.ask("/api/state", cookie=cookie, **mark)[0], 403, mark)

    def test_it_starts_with_no_cloudflare_and_knows_nobody(self):
        self.assertEqual(self.ask("/")[0], 403)


if __name__ == "__main__":
    unittest.main()
