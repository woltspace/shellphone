set -euo pipefail
manager="$AGENT-manager"
listener="$AGENT-listener"
trap 'docker rm -f -v "$listener" "$manager" >/dev/null 2>&1 || true' EXIT
docker run --rm -d --network container:"$HOST" --name "$manager" -v /tmp/agents -w /tmp/host python:3.13-slim sleep 600
docker run --rm -d --network container:"$HOST" --name "$listener" --volumes-from "$manager" python:3.13-slim sleep 600
docker exec "$AGENT" tar -C /tmp -cf - clean local.pem | docker exec -i "$listener" tar -C /tmp -xf -
docker exec "$HOST" tar -C /tmp -cf - m public.pem host/.dev.vars |docker exec -i "$manager" tar -C /tmp -xf -
docker cp cloud/lodge/hosted_rooms.py "$manager":/tmp/m/container/lib/
docker cp tests/cloud/lodge-page.py "$manager":/tmp/page.py
docker cp cloud/lodge/listeners.py "$listener":/tmp/listeners.py
sed 's/"test-session"/"pal-test-room-123abc"/' tests/cloud/mock-wolt.py |docker exec -i "$listener" sh -c 'cat >/usr/local/bin/woltspace;chmod +x /usr/local/bin/woltspace'
docker exec -d -e SHELLPHONE_AGENT_HOME=/tmp/agents -e SHELLPHONE_HOSTED_HOME=/tmp/private -e SHELLPHONE_TARGET_SESSION=pal-test-room-123abc -e SSL_CERT_FILE=/tmp/public.pem "$manager" sh -c 'python /tmp/page.py >/tmp/http.log 2>&1'
docker exec -d -e SHELLPHONE_HOSTED_HOME=/tmp/agents -e SHELLPHONE_TARGET_SESSION=pal-test-room-123abc -e WOLTSPACE_INBOX_TOKEN=fixture -e SSL_CERT_FILE=/tmp/local.pem "$listener" sh -c 'export PATH=/tmp/clean/bin:$PATH; python /tmp/listeners.py >/tmp/log 2>&1'
sleep 1
docker cp tests/cloud/lodge-ui.cjs "$BROWSER":/tmp/test/
docker exec -e WIRING=1 "$BROWSER" node lodge-ui.cjs
docker exec "$listener" sh -ec 'test ! -e /tmp/private/setup; test "$(wc -l </tmp/deliveries)" = 1'
