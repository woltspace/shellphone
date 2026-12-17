import json, os, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def api(key, path, data=None, status=200, room=None,role="person"):
    payload = data if isinstance(data, bytes) else json.dumps(data).encode() if data is not None else None
    req = Request((room or base)+path, payload, {"X-Join-Role":role,"Authorization":"Bearer "+key})
    try:
        with urlopen(req,timeout=10) as r:
            assert r.status == status, (path,r.status,status)
            return json.load(r) if "json" in r.headers.get_content_type() else r.read()
    except HTTPError as e:
        assert e.code == status, (path,e.code,status)
def invite(role,ttl=600):
    return api(owner,"invite",dict(role=role,ttl=ttl))
def token(inv):
    return inv["link"].split("#")[1]
def cli(*args,fail=False):
    result = subprocess.run(["/tmp/clean/bin/shellphone","connector",*args],capture_output=True,text=True)
    assert bool(result.returncode)==fail, result.stderr
    if fail: assert "401" in result.stderr
    return result.stdout.strip()
def revoke(member):
    api(owner,"revoke",dict(id=member))
def fresh():
    os.environ["HOME"]=tempfile.mkdtemp()
def init():
    global base,owner
    base="http://127.0.0.1:8787/r/"+uuid.uuid4().hex+"/"
    owner=api("fixture-only","init",{})["key"]
    fresh()
if sys.argv[1]=="start":
    init()
    api("fixture-only","init",{},403)
    inv=invite("person")
    assert b"Join" in urlopen(base).read()
    api(token(inv),"join",{},403,role="agent")
    person=api(token(inv),"join",{})
    api(token(inv),"join",{},403)
    api(person["key"],"send",{"body":"persist"})
    revoke(person["id"])
    api(person["key"],"messages",status=401)
    old=invite("person",1)
    unused=invite("agent")
    revoke(unused["id"])
    api(token(unused),"join",{},403,role="agent")
    print("PASS preview, single use, unused cancellation, session revocation")
    inv=invite("agent")
    agent=cli("join",inv["link"])
    assert cli("me")==agent
    path=Path.home()/".shellphone-local.json"
    assert path.stat().st_mode & 0o777 == 0o600
    key=json.loads(path.read_text())["key"]
    api(key,"invite",{"role":"person"},403)
    api(key,"me",status=401,room=base.replace("/r/","/r/other-"))
    api(token(inv),"join",{},403,role="agent")
    revoke(agent)
    cli("me",fail=True)
    print("PASS pip-only guest pairing, scoped key, replay refusal and immediate revocation")
    boot=api(owner,"me")["boot"]
    time.sleep(14)
    api(token(old),"join",{},403)
    print("PASS expiry. Instance recreated after 14s idle:",api(owner,"me")["boot"]!=boot)
    Path("fixture").write_text(json.dumps([base,owner,api(owner,"me")["boot"]]))
elif sys.argv[1]=="restart":
    base,owner,boot=json.loads(Path("fixture").read_text())
    assert api(owner,"me")["boot"]!=boot
    assert [m["body"] for m in api(owner,"messages")]==["persist"]
    print("PASS Wrangler process restart with prior key and message")
elif sys.argv[1]=="offline":
    init()
    a,b=[api(token(invite("person")),"join",{})["key"] for _ in range(2)]
    agent=cli("join",invite("agent")["link"])
    key=json.loads((Path.home()/".shellphone-local.json").read_text())["key"]
    api(owner,"grant",dict(agent=agent,thread="chat"))
    api(owner,"grant",dict(agent=agent,thread="main"),403)
    assert cli("pull")==""
    for thread in ("main","private","later"):
        api(a,"send",dict(thread=thread,body="excluded"))
        api(key,"messages?thread="+thread,status=403)
        api(key,"send",dict(thread=thread,body="excluded"),403)
        file=api(b,"upload?thread="+thread,b"hidden")["file"]
        api(key,"download?id="+file+"&thread=chat",status=403)
        api(key,"upload?thread="+thread,b"hidden",403)
    print("PASS main and ungranted threads closed for read/send/upload/download")
    for i in range(53):
        api((a,b)[i%2],"send",dict(thread="chat",body=str(i)))
    api(key,"messages?thread=chat&limit=101",status=400)
    assert len(api(b,"messages?thread=chat&limit=3"))==3
    rows=list(map(json.loads,cli("pull").splitlines()))
    assert [m["body"] for m in rows]==list(map(str,range(53)))
    assert cli("pull")==""
    replay=subprocess.run(["/tmp/clean/bin/python","-I","-c",
        "from shellphone.cloud import *;import sys;deliver(json.loads(state.read_text()),json.load(sys.stdin))"],
        input=json.dumps(rows),capture_output=True,text=True,check=True)
    assert replay.stdout==""
    api(owner,"grant",dict(agent=agent,thread="later"))
    assert json.loads(cli("pull"))["thread"]=="later"
    mid=int(cli("send","chat","caught up"))
    assert api(a,"messages?thread=chat&after="+str(mid-1))[0]["body"]=="caught up"
    print("PASS offline two-person chat, 53 ordered messages over two pages, restart, replay, late grant, agent reply")
    blob=b"z"*(1024*1024)
    file=api(key,"upload?thread=chat",blob)["file"]
    assert api(b,"download?id="+file)==blob
    assert api(key,"download?id="+file)==blob
    api(key,"upload?thread=chat",blob+b"!",413)
    revoke(agent)
    api(key,"download?id="+file,status=401)
    cli("pull",fail=True)
    print("PASS R2 1 MiB round trip, 1 byte over refused, revocation blocks file and pull")
