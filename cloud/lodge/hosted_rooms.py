"""Owner-only Shellphone provisioning. No credential enters the room list."""
import json
import os
import re
import secrets
import tempfile
import threading
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request

lock = threading.Lock()


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def post(url, key, **fields):
    req = Request(url, json.dumps(fields).encode(), {
        "User-Agent": "Shellphone-Lodge/0.0.12", "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with build_opener(Direct).open(req, timeout=20) as r:
        return json.loads(r.read() or b"{}")


def write(path, value):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        f.write(value)
    Path(f.name).replace(path)


def manage(data):
    with lock:
        try:
            return operation(data)
        except (OSError, ValueError, KeyError):
            return 502, {"error": "Could not reach the room service"}


def operation(data):
    home = Path(os.environ.get("SHELLPHONE_HOSTED_HOME", Path.home()/".shellphone-hosted"))
    if not (home/"origin").is_file():
        return 503, {"error": "Hosted rooms are not configured"}
    origin = (home/"origin").read_text().strip()
    if not re.fullmatch(r"https://[a-z0-9.-]+(?::[0-9]+)?", origin):
        raise ValueError()
    action = data.get("action")
    if action == "list":
        rooms = [json.loads(f.read_text()) for f in sorted(home.glob("room-*.json"))]
        return 200, {"rooms": [{"name": r["name"], "slug": r["slug"]} for r in rooms if r.get("ready")]}
    if action == "create":
        name = data.get("name")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 48:
            return 400, {}
        slug = secrets.token_hex(12)
        path = home/f"room-{slug}.json"
        room = post(origin+"/rooms", (home/"setup").read_text().strip())
        if not re.fullmatch(re.escape(origin)+r"/r/[0-9a-f]{64}/", room["base"]):
            raise ValueError()
        room.update(slug=slug, name=name.strip())
        write(path, json.dumps(room))
        post(room["base"]+"provision", room["key"], thread="chat")
        post(room["base"]+"stream", room["key"], thread="chat", body="Welcome to "+name.strip())
        if os.environ.get("SHELLPHONE_TARGET_SESSION"):
            operation({"action":"pair","slug":slug})
        room["ready"] = True
        write(path, json.dumps(room))
        return 200, {"slug": slug}
    slug = data.get("slug")
    if not isinstance(slug,str) or not re.fullmatch("[a-f0-9]{24}",slug):
        return 400, {}
    room = json.loads((home/f"room-{slug}.json").read_text())
    base,key = room["base"],room["key"]
    if not re.fullmatch(re.escape(origin)+r"/r/[0-9a-f]{64}/",base):
        raise ValueError()
    if action=="people":
        return 200,post(base+"people",key,action=data.get("operation"),id=data.get("id"))
    if action in ("host", "person"):
        return 200, {"link":post(base+"invite",key,role=action)["link"]}
    if action == "pair":
        folder=Path(os.environ.get("SHELLPHONE_AGENT_HOME",home))/slug
        folder.mkdir(mode=0o700,exist_ok=True)
        write(folder/"origin",origin)
        path=folder/"agent.json"
        if not path.exists():
            token=post(base+"invite",key,role="agent")["link"].split("#")[1]
            req=Request(base+"join",b"{}",{"User-Agent":"Shellphone-Lodge/0.0.12","X-Join-Role":"agent","Authorization":"Bearer "+token})
            with build_opener(Direct).open(req,timeout=15) as res:
                agent=json.load(res)
            write(path,json.dumps(dict(agent,base=base,cursors={})))
        agent=json.loads(path.read_text())
        post(base+"grant",key,thread="chat",agent=agent["id"])
        return 200, {"paired":True}
    return 400, {}


if __name__=="__main__":
    code, room = operation({"action":"create","name":"Shellphone"})
    operation(dict(room,action="pair"))
    for role in ("host","person"):
        link=operation(dict(room,action=role))[1]["link"]
        if os.environ.get("DRY_RUN"):
            assert link.startswith("https://127.0.0.1:8787/r/")
            print("PASS", role, "link generated")
        else:
            print(role,link)
    print("Room",room["slug"])
