"""One private room. Only JSON text crosses the model boundary."""
import json, os, sys, time, hashlib, re
from pathlib import Path
from shellphone import cloud
root=Path(os.environ.get("SHELLPHONE_TEXT_STATE","/tmp/text-bridge"))
root.mkdir(mode=0o700,exist_ok=True)
pending=root/"pending"
def deliver(record,session,row):
    if row["role"]!="person" or row["thread"]!="chat":return
    rid=row["sender"]+"-"+row["cid"]
    thread=row.get("reply") or rid
    if not re.fullmatch("[a-z0-9-]{1,110}",thread):raise ValueError()
    guest=root/"guest"
    if not guest.exists():guest.write_text(row["sender"])
    if guest.read_text()!=row["sender"]:return
    key=hashlib.sha256(rid.encode()).hexdigest()
    if (root/key).exists():return
    if not pending.exists():
        tmp=root/"next"
        tmp.write_text(json.dumps(dict(key=key,thread=thread,text=row["body"])))
        tmp.replace(pending)
    while pending.exists():time.sleep(.25)
    if not (root/key).exists():raise OSError("Interrupted delivery")
if sys.argv[1]=="listen":
    cloud.deliver=deliver
    cloud.listen(json.loads(cloud.state.read_text()),False,"text-only")
elif sys.argv[1]=="next":
    while not pending.exists():time.sleep(.25)
    print(json.dumps({"guest":json.loads(pending.read_text())["text"]}))
elif sys.argv[1]=="reply":
    req=json.loads(pending.read_text())
    ready=False
    result=None
    for line in sys.stdin:
        msg=json.loads(line)
        if msg.get("type")=="system" and msg.get("subtype")=="init":
            if msg.get("tools")!=[] or msg.get("mcp_servers")!=[]:sys.exit("Unexpected model tools")
            ready=True
        if msg.get("type")=="result" and not msg.get("is_error"):
            result=msg.get("result")
    if not ready or not isinstance(result,str) or not 0<len(result)<=4096:sys.exit("No verified text reply")
    record=json.loads(cloud.state.read_text())
    marker=root/req["key"]
    with marker.open("x") as f:f.write("sending")
    cloud.call(record["base"],record["key"],"stream",dict(thread="chat",reply=req["thread"],cid=req["key"],body=result))
    marker.write_text("sent")
    pending.unlink()
    print("Reply posted. Tools and MCP servers both empty.",file=sys.stderr)
