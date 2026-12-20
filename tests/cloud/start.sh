set -eu
umask 077
cp /worker/{worker.js,join.html,wrangler.jsonc} .
if [ "${SHORT_TTL:-0}" = 1 ]; then sed -i "s/IDLE=604800, MAX_AGE=2592000/IDLE=4, MAX_AGE=7/;s/RENEW_EVERY=3600/RENEW_EVERY=1/" worker.js; fi
if [ "${SLOW_STORE:-0}" = 1 ]; then
  sed -i '/await this.env.FILES.put(objectKey,bytes);/a\        this.saving=true; await new Promise(done=>setTimeout(done,1800)); this.saving=false;' worker.js
  sed -i 's/json({id,role,boot:this.boot})/json({id,role,boot:this.boot,saving:!!this.saving,stored:(await this.env.FILES.list({prefix:this.ctx.id.toString()+"\/"})).objects.length})/' worker.js
fi
if [ -f pid ]; then
  if grep -qFf <(cut -d= -f2 .dev.vars) server.log; then exit 1; fi
  kill -TERM -- "-$(cat pid)" || true
  sleep 2
fi
if [ ! -f .dev.vars ]; then
  node -e 'process.stdout.write("SETUP_SECRET="+require("crypto").randomBytes(32).toString("hex")+"\n")' >.dev.vars
fi
setsid node_modules/.bin/wrangler dev --local --local-protocol https --ip 127.0.0.1 --port 8787 --persist-to /tmp/state >server.log 2>&1 &
echo $! >pid
for i in {1..50}; do
  curl -ks https://127.0.0.1:8787/ >/dev/null && exit 0
  sleep .4
done
exit 1
