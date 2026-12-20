from hosted_rooms import post
import json,glob,secrets,urllib.request,ssl,os
room=json.load(open(glob.glob('/tmp/owner/room-*.json')[0]))
base=room["base"]
if not os.path.exists('/tmp/auto-question'):
    token=post(base+"invite",room["key"],role="person")["link"].split("#")[1]
    req=urllib.request.Request(base+"join",b"{}",{"Authorization":"Bearer "+token,"X-Join-Role":"person"})
    cookie=urllib.request.urlopen(req).headers["Set-Cookie"].split(";")[0]
    nonce=secrets.token_hex(4)
    msg="Room check "+nonce+". Please repeat the code and invent a short raccoon-themed name for our test room."
    root="trial-"+nonce
    req=urllib.request.Request(base+"stream",json.dumps(dict(thread="chat",body=msg,reply=root)).encode(),{"Origin":"https://127.0.0.1:8787","Cookie":cookie})
    urllib.request.urlopen(req).read()
    open('/tmp/auto-question','w').write(root)
else:
    root=open('/tmp/auto-question').read()
    req=urllib.request.Request(base+"stream?thread=chat&offset=-1",headers={"Authorization":"Bearer "+room["key"]})
    rows=json.load(urllib.request.urlopen(req))
    answers=[r for r in rows if r["role"]=="agent" and r.get("reply")==root]
    assert len(answers)==1 and answers[0]["reply"]==root and root[6:] in answers[0]["body"]
    print("PASS exactly one agent reply, same thread and correct nonce",answers[0]["body"][:120])
