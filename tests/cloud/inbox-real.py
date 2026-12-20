import os,sys,json,tempfile,threading,shlex,subprocess
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
sys.path.insert(0,"/tmp/test")
from inbox_support import inbox,reader,limits
from shellphone import cloud
store=inbox.Store(Path(tempfile.mkdtemp()),limits(key_chars=200,name_chars=200))
session="pal-test-room-123abc"
target=reader(store,session)
token=reader(store,"agent-test-room-abcdef","agent")
class Route(BaseHTTPRequestHandler):
    def do_POST(self):
        assert self.path=="/inbox/send"
        data=json.loads(self.rfile.read(int(self.headers["content-length"])))
        receipt=store.send(self.headers["X-Woltspace-Inbox-Token"],data["to"],data["key"],data["text"],data["session"])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"ok":True,"result":{"seq":receipt.seq}}).encode())
server=HTTPServer(("127.0.0.1",0),Route)
threading.Thread(target=server.serve_forever,daemon=True).start()
os.environ.update(WOLTSPACE_API="http://127.0.0.1:"+str(server.server_port),WOLTSPACE_INBOX_TOKEN=token,PATH="/tmp/container/bin:"+os.environ["PATH"])
record=json.loads(cloud.state.read_text())
record["cursors"]={}
cloud.catch_up(record,session=session)
record["cursors"]={}
cloud.catch_up(record,session=session)
for text in ("hello from phone","sent live"):
    msg=store.fetch(target)
    assert text in msg.body
    store.ack(target,msg.seq,msg.claim)
    args=shlex.split(msg.body.split("Reply in this thread with:\n")[1].split(" <<")[0])
    assert args[4:6]==["reply","chat"]
    subprocess.run(args[1:],input="reply from inbox",text=True,check=True)
assert store.fetch(target) is None
print("PASS actual Lodge CLI and inbox store, session-specific delivery, replay deduplication, ACK and thread replies through fixture HTTP adapter")
