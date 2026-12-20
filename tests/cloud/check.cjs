const assert=require("node:assert/strict");
const check=require("../../cloud/check.cjs");
const id="1".repeat(32),name="shellphone-personal-trial";
async function test(mode){
 const env={CLOUDFLARE_API_TOKEN:"dummy"};
 if(mode==="pinned")env.CLOUDFLARE_ACCOUNT_ID=id;
 const calls=[];
 const result=await check(env,async(url,init)=>{
  assert.equal(init.method,"GET");
  assert.ok(url.startsWith("https://api.cloudflare.com/client/v4/accounts"));
  const path=new URL(url).pathname;
  let data;
  if(path.endsWith("/accounts")){
    assert.notEqual(mode,"pinned");
    data=mode==="multiple"?[{id},{id}]:[{id}];
  }else if(path.endsWith("/workers/subdomain"))data={subdomain:mode==="subdomain"?"":"demo"};
  else if(path.endsWith("/workers/scripts"))data=mode==="worker"?[{id:name}]:[];
  else if(path.endsWith("/r2/buckets"))data={buckets:mode==="bucket"?[{name}]:[]};
  else throw Error();
  return {ok:mode!=="denied",status:403,json:async()=>({success:true,result:data})};
 },(bin,args,options)=>{
   assert.equal(bin,"wrangler");calls.push(args.join(" "));
   if(args[0]==="r2"){assert.equal(options.env.CLOUDFLARE_ACCOUNT_ID,id);if(mode==="noR2")throw Error()}
 },()=>{});
 assert.equal(result,id);
 assert.deepEqual(calls,["whoami","r2 bucket list"]);
}
(async()=>{
 await test("ok");await test("pinned");
 for(const [mode,re] of Object.entries({multiple:/select one/,subdomain:/Set up/,worker:/Worker name/,bucket:/bucket name/,denied:/403/,noR2:/r2 bucket list/}))await assert.rejects(test(mode),re);
 console.log("PASS single and explicit accounts, ambiguous account, denied access, missing subdomain, unavailable R2, Worker and bucket conflicts");
})();
