"""A grant authenticates fixed calls for one room and cannot be replayed."""
import hashlib
import hmac
import http.client
import http.server
import importlib.util
import json
from pathlib import Path
import secrets
import threading
import time


def test_room_grant(tmp_path, monkeypatch):
    monkeypatch.setenv("SHELLPHONE_DATA", str(tmp_path))
    spec = importlib.util.spec_from_file_location("native_room",Path(__file__).parents[1]/"room.py")
    room = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(room)
    room.add_person("owner@test","Owner")
    key = secrets.token_hex(32).encode()
    path = tmp_path/"native.key"
    (tmp_path/"native.host").write_text("test.local")
    path.write_bytes(key)
    path.chmod(0o600)
    with http.server.ThreadingHTTPServer(("127.0.0.1",0), room.Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()

        def request(data, secret=key, offset=0, token=None, host="test.local"):
            raw = json.dumps(data).encode()
            token = token or f"{int(time.time())+offset}:{secrets.token_hex(16)}"
            tag = f"{host}:{token}:".encode()
            proof = hmac.digest(secret,b"request:"+tag+raw,hashlib.sha256).hex()
            client = http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
            try:
                client.request("POST","/lodge/native",raw,{"Host":host,"X-Native":token+":"+proof})
                response = client.getresponse()
                envelope = json.loads(response.read())
                if response.status == 200:
                    digest = hmac.digest(key,b"reply:"+tag+envelope["data"].encode(),hashlib.sha256)
                    assert digest.hex() == envelope["proof"]
                return response.status
            finally:
                client.close()

        try:
            read = dict(op="read",after=0)
            assert request(read,host="test.local:8000")==401
            assert request(read,host="other.local")==401
            assert request(read, b"wrong")==401
            assert request(read, offset=-180)==401
            token = f"{int(time.time())}:{secrets.token_hex(16)}"
            assert request(read,token=token)==200
            assert request(read,token=token)==401
            assert request(dict(op="admin"))==400
            assert request(dict(op="revoke"))==200
            assert request(read)==401
        finally:
            server.shutdown()


def test_one_time_pairing(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    monkeypatch.setenv("SHELLPHONE_DATA", str(tmp_path))
    spec = importlib.util.spec_from_file_location("pair_room",Path(__file__).parents[1]/"room.py")
    room = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(room)
    owner = room.add_person("owner@test","Owner")
    guest = room.add_guest("Guest")
    room.LOCAL["owner"] = owner
    hostname = "studio.example.org"
    room.OUTSIDE = SimpleNamespace(open=True, host=hostname)
    with http.server.ThreadingHTTPServer(("127.0.0.1",0), room.Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        private = X25519PrivateKey.generate()

        def start(host="pair.localhost"):
            client = http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=5)
            try:
                body = json.dumps({"public":private.public_key().public_bytes_raw().hex(),"room":hostname})
                client.request("POST","/lodge/pair",body,{"Host":host})
                response = client.getresponse()
                data = json.loads(response.read())
                if response.status != 200:
                    return response.status
                return room.pairing_material(private,bytes.fromhex(data["public"]),hostname)
            finally:
                client.close()

        try:
            assert start(hostname)==403 and not room.PAIR_REQUESTS
            code,chat,alerts = start()
            assert chat!=alerts
            approve = {"op":"approve","code":code}
            assert room.manage_lodges(guest,approve)[0]==403
            assert room.manage_lodges(owner,approve)[0]==200
            assert (tmp_path/"native.key").read_bytes()==chat
            assert (tmp_path/"alerts.key").read_bytes()==alerts
            assert room.manage_lodges(owner,approve)[0]==400
            assert room.manage_lodges(guest,{"op":"disconnect"})[0]==403
            assert room.manage_lodges(owner,{"op":"disconnect"})[0]==200
            assert not (tmp_path/"native.key").exists()
            assert not (tmp_path/"alerts.key").exists()
            code,_,_ = start()
            room.PAIR_REQUESTS[code]=(0,*room.PAIR_REQUESTS[code][1:])
            assert room.manage_lodges(owner,{"op":"approve","code":code})[0]==400
            for _ in range(3):
                assert room.manage_lodges(owner,approve)[0]==400
            assert room.manage_lodges(owner,approve)[0]==429
        finally:
            server.shutdown()
