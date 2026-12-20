set -euo pipefail
umask 077
export SHELLPHONE_HOSTED_HOME=/tmp/private
cd /tmp/host
export PATH="$PWD/node_modules/.bin:$PATH"
case "$1" in
prepare)
 node -e 'const fs=require("fs"),c=JSON.parse(fs.readFileSync("wrangler.jsonc"));
 c.name="shellphone-personal-trial";c.workers_dev=true;c.preview_urls=false;
 c.r2_buckets[0].bucket_name="shellphone-personal-trial";
 c.assets={directory:"../dist",binding:"UI",run_worker_first:["/r/*","/rooms"]};
 fs.writeFileSync("wrangler.jsonc",JSON.stringify(c))'
 wrangler deploy --dry-run --outdir /tmp/bundle
 exit;;
local)
 export DRY_RUN=1
 openssl rand -hex 32 >/tmp/private/setup
 printf 'SETUP_SECRET=%s\n' "$(cat /tmp/private/setup)" >.dev.vars
 wrangler dev --local --local-protocol https --ip 127.0.0.1 --port 8787 >server.log 2>&1 &
 for i in {1..60}; do curl -kfsS https://127.0.0.1:8787/ >/dev/null 2>&1 && break; sleep .5; done
 openssl s_client -connect 127.0.0.1:8787 </dev/null 2>/dev/null |openssl x509 >/tmp/cert.pem
 export SSL_CERT_FILE=/tmp/cert.pem
 echo 'https://127.0.0.1:8787' >/tmp/private/origin;;
live)
 test -s /tmp/checked-account
 CLOUDFLARE_ACCOUNT_ID=$(cat /tmp/checked-account)
 export CLOUDFLARE_ACCOUNT_ID
 read -r CLOUDFLARE_API_TOKEN
 export CLOUDFLARE_API_TOKEN
 if ! test -f /tmp/private/setup; then
   wrangler r2 bucket create shellphone-personal-trial
   openssl rand -hex 32 >/tmp/private/setup
 fi
 wrangler deploy --keep-vars | tee /tmp/deployed
 grep -Eo 'https://shellphone-personal-trial\.[a-z0-9-]+\.workers\.dev' /tmp/deployed | sed -n '1p' >/tmp/private/origin || true
 test -s /tmp/private/origin || { echo "No workers.dev URL in deploy output" >&2; exit 1; }
 wrangler secret put SETUP_SECRET </tmp/private/setup
 unset CLOUDFLARE_API_TOKEN
 ready=false
 for i in {1..60}; do
   if curl --max-time 5 -fsS "$(cat /tmp/private/origin)/" >/dev/null 2>&1; then ready=true; break; fi
   sleep 2
 done
 "$ready" || { echo "Worker readiness check failed" >&2; exit 1; };;
*) exit 2;;
esac
python3 hosted_rooms.py
