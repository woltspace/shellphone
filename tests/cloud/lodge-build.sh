set -euo pipefail
bash tests/cloud/setup.sh
docker exec "$HOST" mkdir -p /tmp/m/container/lib /tmp/personal/web/src
docker cp web/src/People.tsx "$HOST":/tmp/personal/web/src/
docker cp cloud "$HOST":/tmp/personal/
(cd ../manager065; COPYFILE_DISABLE=1 tar -cf - lodge/{src,package.json,package-lock.json,tsconfig.json,public,index.html,vite.config.ts} container/connectors/phone/phone_connector.py) | docker exec -i -w /tmp/m "$HOST" tar -xf -
docker exec -w /tmp/m "$HOST" bash -ec 'python3 /tmp/personal/cloud/lodge/overlay.py && cd lodge && npm ci --no-audit --no-fund && npm run build'
docker exec "$HOST" bash /src/start.sh
docker exec "$HOST" bash -ec 'openssl s_client -connect 127.0.0.1:8787 </dev/null 2>/dev/null |openssl x509 >/tmp/public.pem'
for p in page_origin managed_rooms shellphone_directory; do docker cp ../manager065/container/lib/$p.py "$HOST":/tmp/m/container/lib/; done
docker exec -d -e SHELLPHONE_HOSTED_HOME=/tmp/rooms -e SHELLPHONE_TARGET_SESSION=pal-test-room-123abc -e SSL_CERT_FILE=/tmp/public.pem "$HOST" sh -c 'python3 /src/lodge-page.py >/tmp/http.log 2>&1'
