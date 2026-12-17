set -eu
cp /worker/{worker.js,join.html,wrangler.jsonc} .
if [ -f pid ]; then
  kill -TERM -- "-$(cat pid)" || true
  sleep 2
fi
echo "BOOTSTRAP=$1" >.dev.vars
setsid node_modules/.bin/wrangler dev --local --ip 127.0.0.1 --port 8787 --persist-to /tmp/state >server.log 2>&1 &
echo $! >pid
for i in {1..40}; do
  curl -sf http://127.0.0.1:8787/r/check/ >/dev/null && exit 0
  sleep .5
done
tail -20 server.log
exit 1
