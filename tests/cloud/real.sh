#!/usr/bin/env bash
set -euo pipefail
export HOST=sp-worker-$$ AGENT=sp-client-$$ BROWSER=sp-browser-$$
trap 'docker rm -f "$AGENT" "$BROWSER" "$HOST" >/dev/null 2>&1 || true' EXIT
bash tests/cloud/setup.sh
docker cp web "$HOST":/tmp/web
docker exec -w /tmp/web "$HOST" npm ci --no-fund --no-audit
docker exec "$HOST" bash /src/build-ui.sh
for p in icon-512.png icon-180.png room-icon.png; do docker cp "$p" "$HOST":/tmp/dist/; done
docker exec "$HOST" bash /src/real-start.sh
bash tests/cloud/build-agent.sh
for test in live answer limits mod; do docker cp "tests/cloud/$test.cjs" "$BROWSER":/tmp/test/; done
docker exec "$HOST" cat .dev.vars |docker exec -i "$BROWSER" node live.cjs
bash tests/cloud/lodge-check.sh
docker exec -e HOME=/tmp/fixture "$AGENT" /tmp/clean/bin/shellphone connector rotate
docker exec "$AGENT" sh -ec 'for i in $(seq 40); do if test "$(grep -c listening /tmp/listen.log)" -ge 2; then exit 0; fi; sleep 1; done; exit 1'
docker exec "$BROWSER" node answer.cjs
docker exec "$AGENT" sh -ec 'kill "$(cat /tmp/listener)"'
(cd ../manager065; COPYFILE_DISABLE=1 tar -cf - container/bin/woltspace container/lib test/inbox_support.py)|docker exec -i -w /tmp "$AGENT" tar -xf -
docker exec "$AGENT" ln -s /tmp/clean/bin/python /tmp/container/bin/woltspace-python
docker exec -e HOME=/tmp/fixture "$AGENT" /tmp/clean/bin/python /src/inbox-real.py
docker exec "$HOST" cat .dev.vars |docker exec -i "$BROWSER" node limits.cjs
docker exec "$HOST" cat .dev.vars |docker exec -i "$BROWSER" node mod.cjs
docker exec "$HOST" bash -ec 'openssl s_client -connect 127.0.0.1:8787 </dev/null 2>/dev/null |openssl x509 >/tmp/public.pem; PYTHONPATH=/worker/lodge SSL_CERT_FILE=/tmp/public.pem SHELLPHONE_HOSTED_HOME=$(mktemp -d) python3 /src/manager.py'
