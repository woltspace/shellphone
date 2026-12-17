"""Short, outbound requests to the local Shellphone proof."""
import argparse
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

state = Path.home() / ".shellphone-local.json"


def call(base, key, path, data=None):
    req = Request(base + path, None if data is None else json.dumps(data).encode(),
                  {"X-Join-Role": "agent", "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"Room returned {exc.code}") from None


def save(record):
    tmp = state.with_suffix(".tmp")
    with open(tmp, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
        json.dump(record, out)
    tmp.replace(state)


def main(argv):
    parser = argparse.ArgumentParser(prog="shellphone connector")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("join").add_argument("link")
    sub.add_parser("me")
    sub.add_parser("pull")
    send = sub.add_parser("send")
    send.add_argument("thread")
    send.add_argument("message")
    args = parser.parse_args(argv)
    if args.command == "join":
        if state.exists():
            parser.error("Already paired in this home directory")
        base, _, token = args.link.partition("#")
        if not re.fullmatch(r"http://127\.0\.0\.1:8787/r/[a-z0-9-]{1,48}/", base):
            parser.error("Expected a local test room")
        record = call(base, token, "join", {})
        if record["role"] != "agent":
            parser.error("Expected an agent invite")
        save(dict(record, base=base, cursors={}))
        print(record["id"])
        return
    record = json.loads(state.read_text())
    base, key = record["base"], record["key"]
    if args.command == "me":
        print(call(base, key, "me")["id"])
    elif args.command == "send":
        result = call(base, key, "send", {"thread": args.thread, "body": args.message})
        print(result["id"])
    else:
        cursors = record["cursors"]
        rows = []
        for item in call(base, key, "threads"):
            thread = item["thread"]
            after = cursors.get(thread, 0)
            while True:
                path = "messages?" + urlencode(dict(thread=thread, after=after, limit=50))
                batch = call(base, key, path)
                rows.extend(batch)
                if len(batch) < 50 or batch[-1]["id"] <= after:
                    break
                after = batch[-1]["id"]
        deliver(record, rows)


def deliver(record, rows):
    cursors = record["cursors"]
    for row in sorted(rows, key=lambda row: row["id"]):
        thread = row["thread"]
        if row["id"] <= cursors.get(thread, 0):
            continue
        print(json.dumps(row), flush=True)
        cursors[thread] = row["id"]
        save(record)
