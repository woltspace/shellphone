from hosted_rooms import manage,write
from pathlib import Path
import os
home=Path(os.environ["SHELLPHONE_HOSTED_HOME"])
home.mkdir(mode=0o700,exist_ok=True)
write(home/"origin","https://127.0.0.1:8787")
write(home/"setup",Path(".dev.vars").read_text().split("=")[1].strip())
def op(action,**data):
    code,value=manage(dict(action=action,**data))
    assert code==200,(action,code)
    return value
room=op("create",name="Woods")
assert op("list")["rooms"]==[dict(name="Woods",**room)]
assert op("pair",**room)["paired"]
assert op("host",**room)["link"].split("#")[1].startswith("host.")
assert len(op("person",**room)["link"].split("#")[1])==72
assert manage(dict(action="host",slug="../setup"))[0]==400
print("PASS create/list, agent pairing, host and guest invites, invalid slug denial")
