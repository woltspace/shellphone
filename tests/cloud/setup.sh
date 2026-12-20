set -eu
docker run --rm -d --name ${HOST} -v "$PWD/cloud:/worker:ro" -v "$PWD/tests/cloud:/src:ro" -w /tmp/host -e CI=true -e WRANGLER_SEND_METRICS=false node:22 sleep 3600
docker run --rm -d --name ${BROWSER} --network container:${HOST} -v "$PWD/tests/cloud:/src:ro" -w /tmp/test mcr.microsoft.com/playwright:v1.65.2-noble sleep 3600
docker exec ${HOST} npm install --ignore-scripts --no-audit --no-fund wrangler@4.61.0 @durable-streams/server-cloudflare@0.1.1
docker exec ${BROWSER} npm install --ignore-scripts --no-audit --no-fund playwright@1.65.2
