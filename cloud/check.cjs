const {execFileSync}=require("node:child_process");
const fs=require("node:fs");
const name="shellphone-personal-trial";
function requireOK(ok,message){if(!ok)throw Error(message)}
async function check(env,request=fetch,run=execFileSync,log=console.log){
  const token=env.CLOUDFLARE_API_TOKEN;
  requireOK(token,"Set CLOUDFLARE_API_TOKEN in your private terminal.");
  const wrangler=(args,account="")=>{
    try{run("wrangler",args,{env:{...env,...(account?{CLOUDFLARE_ACCOUNT_ID:account}:{})},timeout:45000,stdio:"ignore"})}
    catch{throw Error("Wrangler "+args.join(" ")+" failed. Check authentication and account permissions.")}
  };
  async function get(path,label){
    let r,j;
    try{
      r=await request("https://api.cloudflare.com/client/v4/accounts"+path,{
        method:"GET",redirect:"error",signal:AbortSignal.timeout(20000),
        headers:{Authorization:"Bearer "+token}});
      if(r.ok)j=await r.json();
    }catch{throw Error(label+" unavailable. Check network access.")}
    requireOK(r.ok&&j?.success===true,label+" failed (HTTP "+r.status+"). Check permissions and service availability.");
    return j;
  }
  wrangler(["whoami"]);
  let id=env.CLOUDFLARE_ACCOUNT_ID;
  if(!id){
    const a=await get("?per_page=2","Account discovery. Set CLOUDFLARE_ACCOUNT_ID if discovery is restricted");
    requireOK(Array.isArray(a.result)&&a.result.length===1&&Number(a.result_info?.total_count??1)===1&&Number(a.result_info?.total_pages??1)===1,"Set CLOUDFLARE_ACCOUNT_ID to select one account.");
    id=a.result[0].id;
  }
  requireOK(/^[a-f0-9]{32}$/i.test(id),"Invalid CLOUDFLARE_ACCOUNT_ID.");
  const sub=await get("/"+id+"/workers/subdomain","workers.dev lookup");
  requireOK(/^[a-z0-9-]+$/.test(sub.result?.subdomain||""),"Set up workers.dev in Workers & Pages.");
  log("OK account ending "+id.slice(-4)+" and workers.dev subdomain");
  const scripts=await get("/"+id+"/workers/scripts","Workers list");
  requireOK(Array.isArray(scripts.result)&&scripts.result.every(s=>typeof s.id==="string")&&!(scripts.result_info?.total_pages>1)&&!(scripts.result_info?.total_count>scripts.result.length),"Incomplete Worker list.");
  requireOK(!scripts.result.some(s=>s.id===name),"Worker name already in use. Stop before deploying.");
  log("OK Worker name available");
  wrangler(["r2","bucket","list"],id);
  const buckets=await get("/"+id+"/r2/buckets?name_contains="+name,"R2 bucket lookup");
  requireOK(Array.isArray(buckets.result?.buckets)&&buckets.result.buckets.every(b=>typeof b.name==="string")&&!buckets.result_info?.cursor&&!buckets.result?.truncated,"Incomplete R2 list.");
  requireOK(!buckets.result.buckets.some(b=>b.name===name),"R2 bucket name already in use. Stop before deploying.");
  log("OK R2 readable and bucket name available. Write permissions untested.");
  return id;
}
module.exports=check;
if(require.main===module)check(process.env).then(id=>fs.writeFileSync("/tmp/checked-account",id,{mode:0o600})).catch(e=>{console.error("CHECK FAILED:",e.message);process.exitCode=1});
