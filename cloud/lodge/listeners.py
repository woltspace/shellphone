"""Run in the connector environment, scoped to an explicitly selected session."""
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path


def main():
    home = Path(os.environ["SHELLPHONE_HOSTED_HOME"]).resolve()
    session = os.environ["SHELLPHONE_TARGET_SESSION"]
    if not os.environ.get("WOLTSPACE_INBOX_TOKEN") or not re.fullmatch(r"[a-z0-9-]+-[a-z]+-[a-z]+-[a-f0-9]{6}", session):
        raise SystemExit("Configure a running Lodge session and inbox credential")
    children = {}
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(0))
    try:
        while True:
            paths = {p for p in home.glob("*/agent.json") if re.fullmatch("[0-9a-f]{24}",p.parent.name)}
            for path, child in list(children.items()):
                if path not in paths or child.poll() is not None:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=10)
                    del children[path]
            for path in paths - children.keys():
                env = dict(os.environ, SHELLPHONE_STATE=str(path))
                env.pop("CLOUDFLARE_API_TOKEN",None)
                children[path]=subprocess.Popen(["shellphone","connector","lodge",session],env=env)
            time.sleep(10)
    finally:
        for child in children.values():
            child.terminate()
        for child in children.values():
            child.wait(timeout=10)


if __name__=="__main__":
    main()
