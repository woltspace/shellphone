#!/usr/bin/env python3
"""Lodge Phone: shellphone as your own phone for your own wolts, on your lodge. One chat per wolt, the Telegram way.

    uvx lodgephone up            # asks nothing when the lodge's Cloudflare setup tells it everything
    uvx lodgephone up            # again, after you add a wolt: only what's missing is done
    lodgephone serve --port N    # what the lodge app runs: the shellphone room, in lodge mode, data in ./data
    lodgephone room ...          # the room's own commands on that data (layout show, voice WOLT nova, ...)

`up`, in order (each step skipped when it's already done):
  1. The phone: a lodge app `lodgephone` (<wolts_dir>/apps/lodgephone: its manifest, its login settings, its data;
     no code: the app runs this package at the version that set it up), in lodge mode: it opens only behind
     Cloudflare Access (team + AUD), for the owner's email only.
  2. The owner, and each of the lodge's wolts, in the phone. Each wolt's key goes to
     <wolts_dir>/.space/shellphone/keys.json (600).
  3. The connector: <wolts_dir>/.space/connectors/shellphone, switched on in the lodge's config for the owner.
  4. The app is started and shared at lodgephone.<your domain>. The lodge starts the connector when it starts:
     after the first `up`, restart the lodge once.

What the phone needs (team, AUD, owner email, address) is read from the lodge's own Cloudflare setup:
  - the address: lodgephone.<the domain of CLOUDFLARE_TUNNEL_URL>
  - the team: the Access organization of CLOUDFLARE_ACCOUNT_ID
  - the AUD: the Access app covering that address (its own, else the domain's wildcard)
  - the owner: the one email that app's allow policies let in. More than one: you're asked which is yours.
Read-only calls with the lodge's CLOUDFLARE_API_TOKEN, kept in this process: never printed, logged or stored.
--owner, --team, --aud and --url override what it reads, or stand in when it can't read it.
"""
import time
import argparse, json, os, re, runpy, shlex, shutil, socket, subprocess, sys, urllib.request
from pathlib import Path

from . import __version__

HERE = Path(__file__).resolve().parent
LODGE = os.environ.get("WOLTSPACE_ENDPOINT", "http://127.0.0.1:7777")
APP = "lodgephone"  # the lodge app (its address: lodgephone.<your apps domain>)
CONNECTOR = "shellphone"  # the lodge connector
CREATURES = {"raccoon", "beaver", "otter", "rodent", "wolf", "dog"}


def say(msg):
    print(msg, flush=True)


def die(msg):
    sys.exit(f"lodgephone: {msg}")


def wolts_dir() -> Path:
    out = subprocess.run(["woltspace", "paths"], capture_output=True, text=True)
    found = re.search(r"^wolts_dir: (.+)$", out.stdout, re.M)
    if not found:
        die("couldn't find the lodge (`woltspace paths` failed). Is woltspace installed?")
    return Path(found.group(1).strip())


def lodge(method, path, body=None):
    req = urllib.request.Request(LODGE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as reply:
        return json.loads(reply.read() or b"null")


def free(port: int) -> bool:
    """Nothing on this computer listens there (another lodge's app, a room): the lodge's own list isn't enough."""
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def write_private(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(path, 0o600)


def lodge_env(wd: Path) -> dict:
    """The lodge's Cloudflare settings from <wolts_dir>/.env. Only CLOUDFLARE_* is read."""
    env = {}
    try:
        for line in (wd / ".env").read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?(CLOUDFLARE_[A-Z_]+)\s*=\s*(.*)", line)
            if m:
                env[m[1]] = m[2].strip().strip("'\"")
    except OSError:
        pass
    return env


def covers(domain: str, host: str) -> bool:
    """An Access app domain covers this host: the same name, or a one-level wildcard (*.example.com). Not a path."""
    d = (domain or "").lower()
    return "/" not in d and (d == host or (d.startswith("*.") and host.endswith(d[1:]) and host.count(".") == d.count(".")))


def from_cloudflare(wd: Path) -> dict:
    """What the lodge's Cloudflare setup says: url, team, aud, owners (allowed emails). Missing keys = couldn't tell.

    Read-only API calls. The token stays in this function: never printed, logged or written anywhere.
    """
    env, got = lodge_env(wd), {}
    host = (re.match(r"https?://([^/:]+)", env.get("CLOUDFLARE_TUNNEL_URL", "")) or [None, ""])[1].lower()
    if "." in host:
        host = f"{APP}.{host.split('.', 1)[1]}"
        got["url"] = f"https://{host}"
    token, account = env.get("CLOUDFLARE_API_TOKEN"), env.get("CLOUDFLARE_ACCOUNT_ID")
    if not (token and account and host):
        return got

    def get(path):
        req = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{account}{path}",
                                     headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=20) as reply:
                body = json.loads(reply.read())
            return body.get("result") if body.get("success") else None
        except Exception:  # no permission, no network: we just can't tell
            return None

    org = get("/access/organizations") or {}
    if re.fullmatch(r"[a-z0-9-]+\.cloudflareaccess\.com", str(org.get("auth_domain", ""))):
        got["team"] = org["auth_domain"]
    apps = [a for a in get("/access/apps") or [] if any(covers(d, host) for d in [a.get("domain")] + (a.get("self_hosted_domains") or []))]
    apps.sort(key=lambda a: str(a.get("domain", "")).startswith("*."))  # its own app before the wildcard
    if apps:
        if re.fullmatch(r"[0-9a-f]{64}", str(apps[0].get("aud", ""))):
            got["aud"] = apps[0]["aud"]
        got["owners"] = sorted({i["email"]["email"].lower() for p in apps[0].get("policies") or [] if p.get("decision") == "allow"
                                for i in p.get("include") or [] if isinstance(i.get("email"), dict) and i["email"].get("email")})
    return got


def pick_owner(owners: list) -> str:
    """One allowed email: that's the owner. Several: ask once. None: ask for it."""
    if len(owners) == 1:
        return owners[0]
    if not sys.stdin.isatty():
        die("couldn't tell which email is yours" + (f" (the phone's Cloudflare login lets in {len(owners)})" if owners else "")
            + ": run again with --owner you@example.com")
    if owners:
        say("The phone's Cloudflare login lets in several people. Which one is you (the phone's owner)?")
        for i, e in enumerate(owners, 1):
            say(f"  {i}. {e}")
        pick = input("Number: ").strip()
        if pick.isdigit() and 1 <= int(pick) <= len(owners):
            return owners[int(pick) - 1]
        die("no owner picked: nothing changed")
    return input("Your email (the one your Cloudflare login uses): ").strip()


def launcher(source: str) -> str:
    return f"uvx --from {shlex.quote(source)} lodgephone serve --port $PORT"


def manifest(port: int, source: str, keeper: str, public: bool = False) -> dict:
    """The app as the lodge reads it. The woltspace.json shipped beside this package is this, with the defaults: so a
    phone put in a lodge by copying that one file and a phone made by `up` are the same app (test_setup holds them equal)."""
    return {"name": APP, "description": "Lodge Phone: your wolts, one chat each", "stack": "python", "port": port,
            "start": launcher(source), "keeper": keeper, "source": "https://github.com/woltspace/shellphone/tree/main/lodgephone",
            "public": public}  # private, like any new app: `lodgephone share` puts it behind the lodge's Cloudflare login


def phone_kind(app_dir: Path) -> str:
    """What is in the app folder: "package" (a phone this command set up: it runs the package), "clone" (one set up
    before the package existed: a clone of the repo, with its own room and page), or "" (some other app)."""
    try:
        start = json.loads((app_dir / "woltspace.json").read_text()).get("start", "")
    except (OSError, ValueError):
        return ""
    return "package" if "lodgephone serve" in start else "clone" if "SHELLPHONE_LODGE=1" in start else ""


def running() -> bool:
    mine = next((x for x in lodge("GET", "/apps") or [] if x.get("name") == APP), None)
    return bool(mine and (mine.get("running") or mine.get("pid")))


def relaunch(app_dir: Path, source: str) -> bool:
    """A package phone runs what this run was asked to install: its room, its page and the connector copied beside
    them always come from the same version. Whether it changed.

    The app is stopped BEFORE its manifest is rewritten, and the manifest says the new version only once nothing
    runs the old one. So a run that fails half way can't leave an old room running under a manifest that already
    names the new one: the next run still sees the old line and does it again."""
    file = app_dir / "woltspace.json"
    manifest = json.loads(file.read_text())
    if manifest.get("start") == launcher(source):
        return False
    if running():
        lodge("POST", f"/apps/{APP}/stop")
        if running():
            die("the phone didn't stop, so it still runs its old version: nothing changed. Stop the lodgephone app, then run this again.")
    manifest["start"] = launcher(source)
    file.write_text(json.dumps(manifest, indent=2) + "\n")
    return True


def room_file() -> Path:
    """The room this phone runs: the one the installed shellphone package carries. In a checkout of the repo, the repo's."""
    import shellphone
    for found in (Path(shellphone.__file__).resolve().parent / "room.py", HERE.parent.parent / "room.py"):
        if found.exists():
            return found
    die("the installed shellphone package carries no room: reinstall lodgephone")


def room(args: list):
    """Run the room on this folder's data, in lodge mode. The mode and the data folder are set before the room is
    loaded: it reads them once, when it starts. A clone-era phone keeps its data in the same place (./data)."""
    # the signed-login door is on exactly when this folder says so: nothing inherited from whoever started the app counts
    for key in ("SHELLPHONE_ACCESS_TEAM", "SHELLPHONE_ACCESS_AUD", "SHELLPHONE_URL"):
        os.environ.pop(key, None)
    for line in (Path(".access.env").read_text().splitlines() if Path(".access.env").exists() else []):
        m = re.fullmatch(r"\s*(SHELLPHONE_[A-Z_]+)=(.*)", line)
        if m:
            os.environ[m[1]] = m[2].strip()
    os.environ["SHELLPHONE_LODGE"] = "1"
    os.environ.setdefault("SHELLPHONE_DATA", str(Path.cwd() / "data"))
    file = room_file()
    sys.argv = [str(file), *args]
    runpy.run_path(str(file), run_name="__main__")


def known_owner(wd: Path) -> str:
    """The owner a phone on this lodge was set up for, if there is one: the connector is on for them."""
    try:
        owners = json.loads((wd / ".space" / "platform" / "config.json").read_text())["channels"][CONNECTOR]["owners"]
        return str(owners[0]) if owners else ""
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return ""


def up(a):
    wd = wolts_dir()
    share = bool(getattr(a, "share", False))
    cf = {}
    if share:  # the Cloudflare door: the lodge's own Cloudflare login, read from its account or given by hand
        cf = {} if (a.owner and a.team and a.aud and a.url) else from_cloudflare(wd)
        a.team, a.aud, a.url = a.team or cf.get("team"), a.aud or cf.get("aud"), a.url or cf.get("url")
        if not (a.team and a.aud):
            die("couldn't read the phone's Cloudflare login from the lodge (CLOUDFLARE_API_TOKEN needs Access: Apps and Policies Read).\n"
                "  Give them instead: --team TEAM.cloudflareaccess.com --aud AUD (Zero Trust > Access > Applications, the app covering "
                + (a.url or f"{APP}.<your domain>") + ")")
        if not re.fullmatch(r"[a-z0-9-]+\.cloudflareaccess\.com", a.team):
            die("--team is your team domain: NAME.cloudflareaccess.com")
        if not re.fullmatch(r"[0-9a-f]{64}", a.aud):
            die("--aud is the Access app's AUD tag (64 hex characters)")
    a.owner = a.owner or known_owner(wd) or (pick_owner(cf.get("owners") or []) if share or sys.stdin.isatty() else "")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", a.owner or ""):
        die("--owner is your email: the name the phone knows you by" + (", the one your Cloudflare login uses" if share else
            " (if you later put the phone behind a Cloudflare login, use the email you sign in there with)"))
    say(f"Owner {a.owner}" + (f" · team {a.team} · address {a.url or '(none)'}" if share else " · on this computer only (lodgephone share adds a Cloudflare login)"))
    app_dir = wd / "apps" / APP
    owner = a.owner.lower()

    # 1. the phone
    apps = lodge("GET", "/apps") or []
    if not app_dir.exists():
        say(f"1. The phone: {app_dir}")
        app_dir.mkdir(parents=True)
        taken = {x.get("port") for x in apps}
        port = next(p for p in range(4090, 4190) if p not in taken and free(p))
        (app_dir / "woltspace.json").write_text(json.dumps(manifest(port, a.source, os.environ.get("WOLTSPACE_WOLT_NAME", ""), share), indent=2) + "\n")
    elif not phone_kind(app_dir):
        die(f"{app_dir} is another app, not a Lodge Phone: nothing changed. Move it away or pick another lodge.")
    elif phone_kind(app_dir) == "clone":
        say(f"1. The phone at {app_dir} was set up from a clone of the repo: its room, page and connector are kept as they are")
    else:
        changed = relaunch(app_dir, a.source)
        say(f"1. The phone is already at {app_dir}: " + (f"it now runs {a.source}" if changed else "keeping it"))
    clone = phone_kind(app_dir) == "clone"
    port = json.loads((app_dir / "woltspace.json").read_text())["port"]
    if share:  # the signed-login door: what the room checks a login against. A phone already shared stays shared on a plain `up`
        env = f"SHELLPHONE_ACCESS_TEAM={a.team}\nSHELLPHONE_ACCESS_AUD={a.aud}\n" + (f"SHELLPHONE_URL={a.url}\n" if a.url else "")
        changed = not (app_dir / ".access.env").exists() or (app_dir / ".access.env").read_text() != env
        if changed and running():  # the room reads its login settings once, when it starts: it is stopped, and seen stopped, before they change
            lodge("POST", f"/apps/{APP}/stop")
            if running():
                die("the phone didn't stop, so it still runs with its old login settings: nothing changed. Stop the lodgephone app, then run this again.")
        write_private(app_dir / ".access.env", env)
        file = app_dir / "woltspace.json"
        m = json.loads(file.read_text())
        if not m.get("public"):
            m["public"] = True
            file.write_text(json.dumps(m, indent=2) + "\n")
    a.shared = (app_dir / ".access.env").exists()
    if a.shared and not share:
        say("   This phone is also behind a Cloudflare login (lodgephone unshare takes that away).")

    # 2. you and your wolts
    # a clone's room is its own file (its data may be older than this package's room expects)
    room = lambda *args: subprocess.run([sys.executable, *(["room.py"] if clone else ["-m", "lodgephone", "room"]), *args], cwd=app_dir, capture_output=True, text=True)
    got = room("add-person", owner, a.name or owner.split("@")[0])
    if got.returncode:
        die(f"couldn't add you to the phone: {got.stderr.strip()[-300:]}")
    keys_file = wd / ".space" / CONNECTOR / "keys.json"
    keys = json.loads(keys_file.read_text()) if keys_file.exists() else {}
    wolts = [w for w in lodge("GET", "/wolts") or [] if (w.get("dir") or w.get("name"))]
    say(f"2. You ({owner}) and {len(wolts)} wolts")
    for w in wolts:
        name = w.get("dir") or w.get("name")
        if name in keys:
            continue
        creature = w.get("base_type") or w.get("type") or "raccoon"
        got = room("add-lodge", name, owner, "--creature", creature if creature in CREATURES else "raccoon",
                   "--url", f"http://127.0.0.1:{port}")
        if got.returncode:
            die(f"couldn't add {name}: {got.stderr.strip()[-300:]}")
        keys[name] = json.loads(got.stdout)["key"]
        say(f"   + {name}")
    write_private(keys_file, json.dumps(keys))

    # 3. the connector
    dest = wd / ".space" / "connectors" / CONNECTOR
    if clone and dest.exists():
        say(f"3. Connector in {dest}: kept (it goes with the clone's room)")
        return finish(a, wd)
    # a clone's connector is the clone's own: this package's may be newer than the clone's room
    source = next((d for d in ([app_dir / "lodgephone" / "connector" / CONNECTOR] if clone else
                               [HERE / "connector" / CONNECTOR, HERE.parent / "connector" / CONNECTOR]) if d.exists()), None)
    if not source:
        die(f"the phone at {app_dir} is a clone of the repo with no connector in it, and this package's connector may not match "
            f"its room: nothing more changed. Update the clone (git pull in {app_dir}), then run this again.")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__"))
    config_file = wd / ".space" / "platform" / "config.json"
    config = json.loads(config_file.read_text()) if config_file.exists() else {}
    config.setdefault("channels", {})[CONNECTOR] = {"enabled": True, "owners": [owner], "room_url": f"http://127.0.0.1:{port}"}
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text(json.dumps(config, indent=2) + "\n")
    say(f"3. Connector in {dest}, on for {owner}")

    finish(a, wd)


def finish(a, wd: Path):
    # 4. start it (a phone whose version or login settings changed was stopped on the way)
    if not running():
        lodge("POST", f"/apps/{APP}/start")
    # Reachable at its address only with the signed-login door on, and only on a lodge with a tunnel of its own:
    # without one the lodge would hand the app a throwaway public address, where no login the phone trusts can be shown.
    named = bool(lodge_env(wd).get("CLOUDFLARE_TUNNEL_URL"))
    if a.shared and named:
        lodge("POST", f"/apps/{APP}/share")
    say("4. The phone is started. On this computer: lodgephone open" + (f"\n   From anywhere: {a.url}, behind your Cloudflare login. On a phone, add it to your home screen." if a.shared and named and a.url else ""))
    if a.shared and not named:
        say("   It is not shared: this lodge has no Cloudflare tunnel of its own (the woltspace cloudflare skill sets one up). Then run: lodgephone share")
    say("   The lodge starts the connector when it starts: restart the lodge once (woltspace restart), the owner's call.")


def the_phone(wd: Path) -> Path:
    app_dir = wd / "apps" / APP
    if not phone_kind(app_dir):
        die("there is no Lodge Phone on this lodge yet: run  lodgephone up")
    return app_dir


def open_phone(a):
    """A one-time link for this computer's browser: it leaves a login there and is then spent. The room's own command
    makes the code, on the phone's own data; nothing about it is kept here."""
    wd = wolts_dir()
    app_dir, owner = the_phone(wd), known_owner(wd)
    if not owner:
        die("this phone has no owner yet: run  lodgephone up --owner YOUR_EMAIL")
    clone = phone_kind(app_dir) == "clone"
    run = lambda *args: subprocess.run([sys.executable, *(["room.py"] if clone else ["-m", "lodgephone", "room"]), *args], cwd=app_dir, capture_output=True, text=True)
    if a.sign_out_all:
        got = run("door-sign-out")
        if got.returncode:
            die(f"couldn't sign out: {got.stderr.strip()[-300:]}")
        return say("Every browser is signed out of this phone's local door. Open it again with: lodgephone open")
    if not running():
        lodge("POST", f"/apps/{APP}/start")
    door = None
    for _ in range(40):  # the room writes down where its door is once it listens
        door = door_of(app_dir)
        if door and door_is_ours(door):
            break
        time.sleep(0.25)
    else:
        die("the phone's local door isn't answering as this phone's own" + (" (this phone's room is older than the local door: update it)" if clone else ": start the lodgephone app, then try again"))
    if not a.print and not sys.stdout.isatty():  # said before a code is made: making one ends the unused one before it
        die("made no link: this isn't a terminal. To have the link printed, ask for it: lodgephone open --print")
    got = run("door-code", owner)
    if got.returncode:
        die(f"couldn't make a link: {got.stderr.strip()[-300:]}")
    link = f"http://{door['host']}:{door['port']}/?k={got.stdout.strip()}"
    note = "(works once, for ten minutes, in a browser on this computer)"
    if a.print:  # only when asked: a link that logs you in is not something to leave in a log
        return say(f"{link}\n{note}")
    import webbrowser
    say("Opening the phone in your browser." if webbrowser.open(link) else f"Couldn't open a browser. Run: lodgephone open --print")


def door_of(app_dir: Path):
    """Where the phone's local door is, from the phone's own data folder, or None."""
    try:
        d = json.loads((app_dir / "data" / "door.json").read_text())
        ok = re.fullmatch(r"lp-[0-9a-f]{20}\.localhost", str(d.get("host", ""))) and isinstance(d.get("port"), int) and re.fullmatch(r"[0-9a-f]{64}", str(d.get("id", "")))
        return d if ok else None
    except (OSError, ValueError, AttributeError):
        return None


def door_is_ours(door: dict) -> bool:
    """Whether what answers on the door's port is this phone's own room: it must answer a fresh question with what only
    the holder of the data folder's secret can work out. Asked of this computer directly, under the door's name."""
    import hashlib, http.client, secrets
    ask = secrets.token_hex(16)
    try:
        c = http.client.HTTPConnection("127.0.0.1", door["port"], timeout=3)
        c.request("GET", f"/door/hello?ask={ask}", headers={"Host": f"{door['host']}:{door['port']}"})
        r = c.getresponse()
        got = json.loads(r.read() or b"{}") if r.status == 200 else {}
        c.close()
    except (OSError, ValueError):
        return False
    return secrets.compare_digest(str(got.get("door", "")), hashlib.sha256(f"{door['id']}:{ask}".encode()).hexdigest())


def unshare(a):
    """Shut the signed-login door: the phone is on this computer only again. Its chats and local logins stay."""
    wd = wolts_dir()
    app_dir = the_phone(wd)
    lodge("POST", f"/apps/{APP}/unshare")
    was = running()
    if was:
        lodge("POST", f"/apps/{APP}/stop")
        if running():
            die("the phone didn't stop, so it still takes the Cloudflare login: stop the lodgephone app, then run this again.")
    (app_dir / ".access.env").unlink(missing_ok=True)
    file = app_dir / "woltspace.json"
    m = json.loads(file.read_text())
    m["public"] = False
    file.write_text(json.dumps(m, indent=2) + "\n")
    if was:
        lodge("POST", f"/apps/{APP}/start")
    say("The phone is on this computer only now: lodgephone open")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="what the lodge app runs")
    s.add_argument("--port", type=int, required=True)
    s = sub.add_parser("room", help="the room's own commands, on this folder's data")
    s.add_argument("args", nargs=argparse.REMAINDER)
    s = sub.add_parser("open", help="open the phone in this computer's browser: a one-time link that leaves a login there")
    s.add_argument("--print", action="store_true", help="print the link instead of opening it")
    s.add_argument("--sign-out-all", action="store_true", help="end every local login instead")
    sub.add_parser("unshare", help="take the phone off its Cloudflare address: this computer only again")
    for name, text in (("up", "set the phone up on this lodge, on this computer only (run it again after you add a wolt)"),
                       ("share", "also put the phone behind the lodge's Cloudflare login, at an address of its own")):
        s = sub.add_parser(name, help=text)
        s.set_defaults(share=name == "share")
        add_up_arguments(s)
    a = ap.parse_args()
    if a.cmd == "serve":
        return room(["serve", "--port", str(a.port)])
    if a.cmd == "room":
        return room(a.args)
    if a.cmd == "open":
        return open_phone(a)
    if a.cmd == "unshare":
        return unshare(a)
    up(a)


def add_up_arguments(s):
    s.add_argument("--from", dest="source", default=f"lodgephone=={__version__}", metavar="SPEC",
                   help="what the app installs to run itself (default: this version from PyPI)")
    s.add_argument("--owner", help="your email: the name the phone knows you by (with share: your Cloudflare login, read from the Access policy when it lets in one person)")
    s.add_argument("--name", help="your name in the phone")
    s.add_argument("--team", help="TEAM.cloudflareaccess.com (read from the lodge's Cloudflare account)")
    s.add_argument("--aud", help="the Access app's AUD tag (read from the Access app covering the phone's address)")
    s.add_argument("--url", help="the phone's address (default: https://lodgephone.<your lodge's domain>)")


if __name__ == "__main__":
    main()
