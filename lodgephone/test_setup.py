"""Lodge Phone setup reads what it needs from the lodge's own Cloudflare setup, and asks only when it can't tell."""
import io, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
from lodgephone import cli as setup  # noqa: E402

AUD = "a" * 64


def reply(result):
    return io.BytesIO(json.dumps({"success": True, "result": result}).encode())


def access_app(domain, aud, *emails):
    return {"domain": domain, "aud": aud,
            "policies": [{"decision": "allow", "include": [{"email": {"email": e}} for e in emails]}]}


class FromCloudflare(unittest.TestCase):
    def lodge(self, env):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        Path(d.name, ".env").write_text(env)
        return Path(d.name)

    def run_with(self, apps, env="CLOUDFLARE_TUNNEL_URL=https://me.example.com\nCLOUDFLARE_API_TOKEN=tok\nCLOUDFLARE_ACCOUNT_ID=acct\n"):
        seen = []

        def fake(req, timeout=0):
            seen.append(req)
            if req.full_url.endswith("/access/organizations"):
                return reply({"auth_domain": "team.cloudflareaccess.com"})
            return reply(apps)
        with mock.patch.object(setup.urllib.request, "urlopen", fake):
            return setup.from_cloudflare(self.lodge(env)), seen

    def test_everything_read_from_the_lodge(self):
        got, seen = self.run_with([access_app("*.example.com", AUD, "Owner@Example.com")])
        self.assertEqual(got, {"url": "https://lodgephone.example.com", "team": "team.cloudflareaccess.com",
                               "aud": AUD, "owners": ["owner@example.com"]})
        self.assertTrue(all(r.get_method() == "GET" for r in seen))  # read-only

    def test_the_phones_own_app_wins_over_the_wildcard(self):
        got, _ = self.run_with([access_app("*.example.com", "b" * 64, "x@example.com"),
                                access_app("lodgephone.example.com", AUD, "me@example.com", "friend@example.com")])
        self.assertEqual((got["aud"], got["owners"]), (AUD, ["friend@example.com", "me@example.com"]))

    def test_path_apps_and_deeper_wildcards_dont_count(self):
        got, _ = self.run_with([access_app("lodgephone.example.com/lodge", AUD, "x@example.com"),
                                access_app("*.example.com.evil", AUD, "x@example.com")])
        self.assertNotIn("aud", got)

    def test_no_token_means_only_the_address(self):
        got, seen = self.run_with([], env="CLOUDFLARE_TUNNEL_URL=https://me.example.com\n")
        self.assertEqual((got, seen), ({"url": "https://lodgephone.example.com"}, []))

    def test_a_refused_call_means_we_cant_tell(self):
        def boom(req, timeout=0):
            raise setup.urllib.error.HTTPError(req.full_url, 403, "no", {}, io.BytesIO(b"{}"))
        with mock.patch.object(setup.urllib.request, "urlopen", boom):
            got = setup.from_cloudflare(self.lodge("CLOUDFLARE_TUNNEL_URL=https://me.example.com\nCLOUDFLARE_API_TOKEN=t\nCLOUDFLARE_ACCOUNT_ID=a\n"))
        self.assertEqual(got, {"url": "https://lodgephone.example.com"})

    def test_the_token_is_never_printed(self):
        out = io.StringIO()
        with mock.patch("sys.stdout", out), mock.patch("sys.stderr", out):
            self.run_with([access_app("*.example.com", AUD, "o@example.com")],
                          env="CLOUDFLARE_TUNNEL_URL=https://me.example.com\nCLOUDFLARE_API_TOKEN=s3cr3t-token\nCLOUDFLARE_ACCOUNT_ID=a\n")
        self.assertNotIn("s3cr3t-token", out.getvalue())


class PickOwner(unittest.TestCase):
    def test_one_allowed_email_is_the_owner(self):
        self.assertEqual(setup.pick_owner(["me@example.com"]), "me@example.com")

    def test_several_ask_once(self):
        with mock.patch("sys.stdin.isatty", return_value=True), mock.patch("builtins.input", return_value="2"), \
             mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(setup.pick_owner(["a@example.com", "b@example.com"]), "b@example.com")

    def test_several_without_a_terminal_stop_and_say_how(self):
        with mock.patch("sys.stdin.isatty", return_value=False), self.assertRaises(SystemExit) as stop:
            setup.pick_owner(["a@example.com", "b@example.com"])
        self.assertIn("--owner", str(stop.exception.code))


class Relaunch(unittest.TestCase):
    def app(self, start):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        Path(d.name, "woltspace.json").write_text(json.dumps({"name": "lodgephone", "port": 4123, "keeper": "softie", "start": start}))
        return Path(d.name)

    def lodge(self, stops=True):
        """A lodge with the phone running: its calls are kept, and a stop works or doesn't."""
        state, calls = {"running": True}, []

        def fake(method, path, body=None):
            calls.append((method, path))
            if path.endswith("/stop") and stops:
                state["running"] = False
            if path.endswith("/start"):
                state["running"] = True
            return [{"name": "lodgephone", "running": state["running"]}] if path == "/apps" else {}
        patch = mock.patch.object(setup, "lodge", fake)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def test_a_package_phone_runs_the_version_asked_for_and_keeps_the_rest(self):
        app, calls = self.app(setup.launcher("lodgephone==0.0.1")), self.lodge()
        self.assertEqual(setup.phone_kind(app), "package")
        self.assertFalse(setup.relaunch(app, "lodgephone==0.0.1"))  # the same one: nothing to restart
        self.assertEqual(calls, [])
        self.assertTrue(setup.relaunch(app, "lodgephone==0.0.2"))
        self.assertIn(("POST", "/apps/lodgephone/stop"), calls)  # stopped before the manifest names the new version
        got = json.loads((app / "woltspace.json").read_text())
        self.assertEqual(got, {"name": "lodgephone", "port": 4123, "keeper": "softie", "start": "uvx --from lodgephone==0.0.2 lodgephone serve --port $PORT"})
        setup.finish(mock.Mock(url=""), app)
        self.assertEqual(calls[-1], ("POST", "/apps/lodgephone/start"))

    def test_a_phone_that_wont_stop_keeps_its_old_version_and_the_next_run_tries_again(self):
        app, calls = self.app(setup.launcher("lodgephone==0.0.1")), self.lodge(stops=False)
        for _ in range(2):  # the second run is not fooled by anything the first one left behind
            calls.clear()
            with self.assertRaises(SystemExit):
                setup.relaunch(app, "lodgephone==0.0.2")
            self.assertIn(("POST", "/apps/lodgephone/stop"), calls)
            self.assertIn("lodgephone==0.0.1", json.loads((app / "woltspace.json").read_text())["start"])

    def test_a_clone_and_another_app_are_told_apart(self):
        self.assertEqual(setup.phone_kind(self.app("SHELLPHONE_LODGE=1 uv run python room.py serve --port $PORT")), "clone")
        self.assertEqual(setup.phone_kind(self.app("npm start")), "")


class ShippedManifest(unittest.TestCase):
    def test_the_file_in_the_repo_is_the_app_up_makes(self):
        shipped = json.loads((Path(__file__).parent / "woltspace.json").read_text())
        self.assertEqual(shipped, setup.manifest(shipped["port"], "lodgephone", "set-me"))
        self.assertEqual(setup.phone_kind(Path(__file__).parent), "package")  # `up` then treats a copied-in folder as its own

    def test_a_phone_nobody_set_up_says_what_to_run_and_stays_closed(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {}, clear=False) as env, mock.patch("os.getcwd", return_value=d), mock.patch.object(setup.Path, "cwd", return_value=Path(d)):
            for k in ("SHELLPHONE_ACCESS_TEAM", "SHELLPHONE_ACCESS_AUD"):
                env.pop(k, None)
            with mock.patch.object(setup.Path, "exists", return_value=False), self.assertRaises(SystemExit) as stop:
                setup.room(["serve", "--port", "1"])
        self.assertIn("uvx lodgephone up", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
