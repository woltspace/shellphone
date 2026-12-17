#!/bin/bash
# Run from the repository root. No published ports or live credentials.
set -euo pipefail
host="shellphone-host-$$"
guest="shellphone-guest-$$"
cleanup() {
  if [ "$?" != 0 ]; then docker exec "$host" tail -30 server.log || true; fi
  docker rm -f "$guest" "$host" >/dev/null 2>&1 || true
}
docker run --rm -d --name "$host" -v "$PWD/tests/cloud:/src:ro" -v "$PWD/cloud:/worker:ro" -w /tmp/host -e CI=true -e WRANGLER_SEND_METRICS=false node:22 sleep 1800 >/dev/null
trap cleanup EXIT
docker run --rm -d --name "$guest" --network "container:$host" -v "$PWD/tests/cloud:/src:ro" -w /tmp/test python:3.13-slim sleep 1800 >/dev/null
docker exec "$host" npm install --ignore-scripts --no-audit --no-fund wrangler@4.61.0
COPYFILE_DISABLE=1 tar -cf - pyproject.toml shellphone/*.py shellphone/README.md room.py connector.py dist sw.js manifest.webmanifest icon-180.png icon-512.png room-icon.png LICENSE | docker exec -i "$guest" bash /src/install.sh
docker exec "$host" bash /src/start.sh fixture-only
docker exec "$guest" python -u /src/check.py start
docker exec "$host" bash /src/start.sh fixture-only
docker exec "$guest" python -u /src/check.py restart
docker exec "$guest" /tmp/clean/bin/python -u /src/check.py offline
if [ "${BROWSER_TEST:-0}" = 1 ]; then bash tests/cloud/browser.sh "$host"; fi
