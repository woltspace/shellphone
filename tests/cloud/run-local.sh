set -euo pipefail
export HOST=sp-personal-$$ AGENT=sp-agent-$$ BROWSER=sp-browser-$$
trap 'docker rm -f "$AGENT" "$BROWSER" "$HOST" >/dev/null 2>&1 || true' EXIT
bash tests/cloud/setup.sh
docker exec "$HOST" bash /src/start.sh
bash tests/cloud/build-agent.sh
bash tests/cloud/first.sh
bash tests/cloud/agent.sh
docker exec "$HOST" python3 /src/count.py before
docker exec "$BROWSER" sh -ec 'cp /src/drop.cjs .; node drop.cjs delete'
docker exec "$HOST" python3 /src/count.py after
docker exec "$HOST" bash /src/start.sh
docker exec "$BROWSER" node drop.cjs restart
docker exec "$HOST" python3 /src/count.py restart
denied=$(docker exec -e HOME=/tmp/guest "$AGENT" /tmp/clean/bin/shellphone connector me 2>&1 || true)
test "$denied" = 'Room returned 404'
echo 'PASS deleted agent key rejected after restart'
docker exec -e SHORT_TTL=1 "$HOST" bash /src/start.sh
docker exec "$BROWSER" sh -ec 'cp /src/expire.cjs .; node expire.cjs'
docker exec "$HOST" bash -ec 'if grep -qFf <(cut -d= -f2 .dev.vars) server.log; then exit 1; fi'
docker exec -e SLOW_STORE=1 "$HOST" bash /src/start.sh
docker exec "$HOST" cat .dev.vars | docker exec -i "$BROWSER" sh -ec 'cp /src/slow.cjs .; node slow.cjs'
docker exec "$HOST" python3 /src/count.py after-races
