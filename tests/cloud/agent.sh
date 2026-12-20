set -eo pipefail
docker exec ${BROWSER} node -e 'process.stdout.write(JSON.parse(require("fs").readFileSync("/tmp/trial")).agent)' | docker exec -i ${AGENT} sh -c 'export HOME=/tmp/guest; mkdir -p "$HOME"; /tmp/clean/bin/shellphone connector join "$(cat)"' |docker exec -i ${BROWSER} node -e '
const fs=require("fs"), member=fs.readFileSync(0,"utf8").trim(), {a}=JSON.parse(fs.readFileSync("/tmp/trial"));
if(!/^[a-f0-9-]{36}$/.test(member)) process.exit(1);
(async()=>{const api=await require("playwright").request.newContext({ignoreHTTPSErrors:true});
const res=await api.post(a.base+"grant",{headers:{Authorization:"Bearer "+a.key},data:{thread:"project",agent:member}});
if(!res.ok())process.exit(1);await api.dispose()})();'
docker exec -e HOME=/tmp/guest ${AGENT} sh -ec 'cd /tmp/clean/bin; ./shellphone connector send project hello >/dev/null; ./shellphone connector pull | grep -q hello; test -z "$(./shellphone connector pull)"'
echo 'PASS HTTPS agent wheel pairing, grant, thread append, catch-up and no replay'
