from pathlib import Path
import http.server,os,sys
sys.path.insert(0,"/tmp/m/container/connectors/phone")
import phone_connector as phone
from hosted_rooms import write
home=Path(os.environ["SHELLPHONE_HOSTED_HOME"])
home.mkdir(mode=0o700,exist_ok=True)
write(home/"origin","https://127.0.0.1:8787")
write(home/"setup",Path(".dev.vars").read_text().split("=")[1].strip())
class Trial(phone.Page):
    def do_GET(self):
        if self.path.startswith("/api/state"):
            return self.answer(200,dict(me="owner",lodge=True,title="Test Lodge",members=dict(people=[dict(email="owner",name="Owner",color="#222")],wolts=[]),shellphones=[],messages=[],tabs=[],working={},seen={},reactions={}))
        super().do_GET()
http.server.ThreadingHTTPServer(("127.0.0.1",9001 if os.getenv("SHELLPHONE_AGENT_HOME") else 9000),Trial).serve_forever()
