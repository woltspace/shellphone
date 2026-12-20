set -euo pipefail
docker cp tests/cloud/mock-wolt.py "$AGENT":/usr/local/bin/woltspace
docker exec "$AGENT" chmod +x /usr/local/bin/woltspace
docker exec "$BROWSER" node -e 'process.stdout.write(JSON.parse(require("fs").readFileSync("/tmp/trial")).agent)' | docker exec -i "$AGENT" sh -ec 'export HOME=/tmp/fixture; mkdir -p "$HOME"; /tmp/clean/bin/shellphone connector join -' |docker exec -i "$BROWSER" node -e '
const fs=require("fs"),agent=fs.readFileSync(0,"utf8").trim(), {a}=JSON.parse(fs.readFileSync("/tmp/trial"));
(async()=>{const api=await require("playwright").request.newContext({ignoreHTTPSErrors:true});
const res=await api.post(a.base+"grant",{headers:{Authorization:"Bearer "+a.key},data:{thread:"chat",agent}});
if(!res.ok())process.exit(1);await api.dispose()})();'
docker exec -e HOME=/tmp/fixture "$AGENT" /tmp/clean/bin/shellphone connector rotate
docker exec -d -e HOME=/tmp/fixture "$AGENT" sh -c 'echo $$ >/tmp/listener; exec /tmp/clean/bin/shellphone connector lodge test-session >/tmp/listen.log 2>&1'
docker exec "$AGENT" sh -ec 'for i in $(seq 60); do test -s /tmp/deliveries && break; sleep 0.5; done'
docker exec "$AGENT" sh -ec 'tail -5 /tmp/listen.log; test "$(wc -l </tmp/deliveries)" = 1'
echo 'PASS catch-up delivered to fixture'
