const fs=require("fs");
const {request,chromium}=require("playwright");
const {a,b,profile,unused,fa,fb}=JSON.parse(fs.readFileSync("/tmp/trial"));
const check=(v,why)=>{if(!v)throw Error(why)};
(async()=>{
  const api=await request.newContext({ignoreHTTPSErrors:true});
  const auth={Authorization:"Bearer "+a.key};
  const ctx=await chromium.launchPersistentContext(profile,{ignoreHTTPSErrors:true});
  try {
    if(process.argv[2]==="delete"){
      check((await ctx.request.get(a.base+"me")).ok(),"missing A session before delete");
      const drop=await api.post(a.base+"delete",{headers:auth,data:{}});
      check(drop.ok(),"owner delete returned "+drop.status());
      console.log("PASS owner delete");
    }
    for(const url of [a.base,a.base+"me",a.base+"download?id="+fa,a.base+"stream?offset=-1"]){
      check((await ctx.request.get(url)).status()===404,"guest after delete");
      check((await api.get(url,{headers:auth})).status()===404,"owner after delete");
    }
    check(!(await ctx.cookies(a.base)).length,"deleted cookie retained");
    const replay=await api.post(a.base+"join",{headers:{"X-Join-Role":"person",Authorization:"Bearer "+unused.split("#")[1]},data:{}});
    check(replay.status()===404,"unused invite");
    const p=await ctx.newPage();
    await p.goto(b.base);
    await p.locator("pre").filter({hasText:"birch"}).waitFor({timeout:4000});
    const file=await ctx.request.get(b.base+"download?id="+fb);
    check(file.ok() && await file.text()==="birch-file","B file");
    check((await api.get(b.base+"me",{headers:{Authorization:"Bearer "+b.key}})).ok(),"B owner");
    console.log("PASS deleted room, session, owner, invite and file unavailable; B remains signed in with history, owner and file");
  }finally{await ctx.close();await api.dispose()}
})().catch(e=>{console.error("FAILED",e.message.split("\n")[0].slice(0,40));process.exitCode=1});
