#!/tmp/clean/bin/python
"""Accept only a single synthetic delivery. Never execute prompt contents."""
import sys,json,shlex,re,os
from pathlib import Path
assert sys.argv[1:7]==["session","send","fixture-test-room-123abc","--from","shellphone","--key"]
prompt=sys.stdin.read().splitlines()
data=json.loads(prompt[1])
args=shlex.split(prompt[3].split(" <<")[0])
assert args[4:6]==["reply","chat"] and re.fullmatch("[a-z0-9-]+",args[6])
assert data["text"].startswith("Room check ")
path=Path("/tmp/request")
if not path.exists():
    Path("/tmp/target").write_text(args[6])
    path.write_text(json.dumps({"guest":data["text"]}))
