#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:---dry-run}
case "$mode" in
  --dry-run) ;;
  --check) : "${CLOUDFLARE_API_TOKEN:?Set a scoped token locally}" ;;
  --live)
    : "${CLOUDFLARE_API_TOKEN:?Set a scoped token locally}"
    test -t 1 || { echo "Use a private terminal for the one-time links"; exit 1; }
    umask 077
    mkdir -p .hosted
    ;;
  *) exit 2;;
esac
id=$(docker run -d --rm -w /tmp/host -e CI=true -e WRANGLER_SEND_METRICS=false node:22 sleep 1800)
trap 'docker stop -t 1 "$id" >/dev/null || true' EXIT
docker exec "$id" mkdir -p /tmp/web /tmp/worker /tmp/private
docker cp cloud/check.cjs "$id":/tmp/host/
docker exec "$id" npm install --ignore-scripts --no-audit --no-fund wrangler@4.61.0 @durable-streams/server-cloudflare@0.1.1
if [[ $mode != --dry-run ]]; then
  printf '%s\n' "$CLOUDFLARE_API_TOKEN" | docker exec -i -e CLOUDFLARE_ACCOUNT_ID "$id" bash -ec 'read -r CLOUDFLARE_API_TOKEN; export CLOUDFLARE_API_TOKEN PATH="$PWD/node_modules/.bin:$PATH"; node check.cjs'
  if [[ $mode == --check ]]; then exit 0; fi
fi
for p in web/{package.json,package-lock.json,tsconfig.json,index.html,vite.config.ts,src}; do docker cp "$p" "$id":/tmp/web/; done
for p in cloud/{worker.js,wrangler.jsonc,join.html,lodge/hosted_rooms.py,stage.sh}; do docker cp "$p" "$id":/tmp/host/; done
docker exec -w /tmp/web "$id" bash -ec 'npm ci --no-audit --no-fund && npm run build'
for p in icon-180.png icon-512.png room-icon.png; do docker cp "$p" "$id":/tmp/dist/; done
docker exec "$id" bash stage.sh prepare
if [[ $mode == --live ]]; then
  docker cp .hosted/. "$id":/tmp/private/
  trap 'docker cp "$id":/tmp/private/. .hosted/ && docker stop -t 1 "$id" >/dev/null' EXIT
  printf '%s\n' "$CLOUDFLARE_API_TOKEN" | docker exec -i "$id" bash stage.sh live
else
  docker exec "$id" bash stage.sh local
fi
