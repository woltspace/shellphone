#!/usr/bin/env bash
# Private terminal only. No credential arguments or credentials in chat.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
case "${1:-}" in
 --check|--live)
   test -t 0 && test -t 1 || { echo "Use a private terminal"; exit 1; }
   unset CLOUDFLARE_API_TOKEN
   read -rsp "Short-lived Cloudflare trial token (hidden): " token
   echo
   CLOUDFLARE_API_TOKEN="$token" bash cloud/deploy.sh "$1"
   unset token
   if [[ $1 == --check ]]; then exit 0; fi;;
 --listen) ;;
 *) echo 'Choose --check, --live, or --listen';exit 2;;
esac
unset CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID
agents=(.hosted/*/agent.json)
[[ ${#agents[@]} == 1 && -f ${agents[0]} ]] || { echo "Expected exactly one paired room";exit 1; }
dir=${agents[0]%/*}
[[ $dir =~ ^\.hosted/[a-f0-9]{24}$ && ! -L $dir && ! -L .hosted ]] || exit 1
id=$(docker run -d --rm --name shellphone-trial-listener --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,source=$PWD/$dir,target=/agent" -w /tmp/test -e SHELLPHONE_STATE=/agent/agent.json -e SHELLPHONE_TEXT_STATE=/agent/receipts python:3.13-slim sleep 3600)
trap 'docker stop -t 1 "$id" >/dev/null || true' EXIT
COPYFILE_DISABLE=1 tar -cf - pyproject.toml shellphone/*.py shellphone/README.md room.py connector.py dist sw.js manifest.webmanifest icon-180.png icon-512.png room-icon.png LICENSE | docker exec -i "$id" bash -c 'mkdir -p /tmp/build;cd /tmp/build;tar -xf -; python -m venv /tmp/clean && /tmp/clean/bin/pip install --quiet .'
docker cp cloud/text-bridge.py "$id":/tmp/
docker exec -d "$id" sh -c 'exec /tmp/clean/bin/python /tmp/text-bridge.py listen >/tmp/listen.log 2>&1'
for i in {1..30}; do
  if docker exec "$id" grep -q '^listening' /tmp/listen.log; then
    echo 'Assistant listening. Leave this terminal open for the trial (up to one hour). Ctrl-C stops replies.'
    bash cloud/answer.sh "$id"
    exit
  fi
  sleep 1
done
echo 'No live connection. Check the agent and Worker before retrying --listen.'
exit 1
