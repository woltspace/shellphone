set -eu
cp /worker/{worker.js,join.html,wrangler.jsonc} .
node -e 'const fs=require("fs"),c=JSON.parse(fs.readFileSync("wrangler.jsonc"));c.assets={directory:"../dist",binding:"UI",run_worker_first:["/r/*","/rooms"]};fs.writeFileSync("wrangler.jsonc",JSON.stringify(c))'
sed '/^cp /d' /src/start.sh >local.sh
bash local.sh
