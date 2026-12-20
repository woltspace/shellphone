const {chromium,request}=require("playwright");
const fs=require("fs");
const origin="https://127.0.0.1:8787";
const profile="/tmp/profile-"+process.pid;
let step="setup",ctx,api;
function check(ok,reason){if(!ok)throw Error(reason)}
const auth=key=>({Authorization:"Bearer "+key});
async function post(url,key,data={},status=[200,201,204]){
 const res=await api.post(url,{headers:auth(key),data});
 check(status.includes(res.status()),"HTTP "+res.status());
 return res;
}
const room=async key=>(await post(origin+"/rooms",key)).json();
const invite=async (r,role="person")=>(await (await post(r.base+"invite",r.key,{role})).json()).link;
async function open(){
 ctx=await chromium.launchPersistentContext(profile,{ignoreHTTPSErrors:true,viewport:{width:390,height:844}});
 ctx.setDefaultTimeout(4500);
 return ctx.pages()[0];
}
async function run(){
 api=await request.newContext({ignoreHTTPSErrors:true});
 const setup=fs.readFileSync(0,"utf8").trim().split("=")[1];
 check(setup?.length===64,"secret length");
 await post(origin+"/rooms","invalid",{},[403]);
 const a=await room(setup),b=await room(setup);
 check(a.base!==b.base && new URL(a.base).origin===origin,"different rooms");
 for(const r of [a,b])await post(r.base+"provision",r.key);
 await post(a.base+"invite",b.key,{role:"person"},[401]);
 console.log("PASS private setup, two rooms on one HTTPS origin, owner isolation");
 let p=await open();
 async function join(r){
   const link=await invite(r);
   await p.goto(link);
   check(p.url()===r.base,"strip fragment");
   const joining=p.waitForResponse(r=>r.url().endsWith("/join"));
   await p.locator("#join").click();
   const response=await joining;
   check(response.ok(),"redeem "+response.status());
   const body=await response.json();
   check(!body.key && body.role==="person","no JS session token");
   await p.locator("input").waitFor();
   const [cookie]=await ctx.cookies(r.base);
   check(cookie?.httpOnly && cookie.secure && cookie.sameSite==="Strict" && cookie.path===new URL(r.base).pathname && cookie.expires>Date.now()/1000,"cookie flags");
   check(!await p.evaluate(()=>document.cookie),"HttpOnly");
   const replay=await api.post(r.base+"join",{headers:{...auth(link.split("#")[1]),"X-Join-Role":"person"},data:{}});
   check(replay.status()===403,"one use");
   return {id:body.id,cookie};
 }
 async function write(text){
   await p.locator("input").fill(text);
   await p.getByText("Send",{exact:true}).click();
   await p.locator("pre").getByText(text,{exact:false}).or(p.locator("pre").filter({hasText:text})).first().waitFor()
 }
 async function visit(r,text,hidden){
   await p.goto(r.base);
   await p.locator("pre").filter({hasText:text}).waitFor();
   check(!(await p.locator("pre").innerText()).includes(hidden),"message isolation")
 }
 step="guest A";
 const ga=await join(a);
 await write("cedar");
 step="guest B";
 const gb=await join(b);
 await write("birch");
 check((await ctx.cookies()).length===2,"two sessions");
 step="reload and switch";
 await p.reload();
 await p.locator("input").waitFor();
 await visit(a,"cedar","birch");
 await visit(b,"birch","cedar");
 await ctx.close(); p=await open();
 await visit(a,"cedar","birch"); await visit(b,"birch","cedar");
 const wrong=await api.get(a.base+"me",{headers:{Cookie:gb.cookie.name+"="+gb.cookie.value}});
 check(wrong.status()===401,"mismatched cookie");
 const foreign=await ctx.request.post(a.base+"delete",{headers:{Origin:"https://example.invalid"},data:{}});
 check(foreign.status()===403,"origin guard");
 console.log("PASS single-use Join, private cookies, reload, switch, browser restart, wrong-room denial");
 step="files";
 async function upload(r,text){
   const res=await ctx.request.post(r.base+"upload",{headers:{Origin:origin},data:Buffer.from(text)});
   check(res.ok(),"upload "+res.status());
   return (await res.json()).file;
 }
 const fa=await upload(a,"cedar-file"),fb=await upload(b,"birch-file");
 async function file(r,id,text){
   const res=await ctx.request.get(r.base+"download?id="+id);
   check(text?res.ok() && await res.text()===text:res.status()===403,"file check");
 }
 await file(a,fa,"cedar-file");await file(b,fb,"birch-file");
 await file(a,fb);await file(b,fa);
 console.log("PASS both R2 round trips and cross-room file denial");
 step="revoke";
 await post(a.base+"revoke",a.key,{id:ga.id});
 check((await ctx.request.get(a.base+"me")).status()===401,"revocation");
 await visit(b,"birch","cedar");
 await join(a);
 const invalid=await ctx.request.post(a.base+"delete",{headers:{Origin:origin},data:{}});
 check(invalid.status()===403,"guest delete denied");
 console.log("PASS revoke A, B survives, fresh invite for A, owner-only deletion");
 const unused=await invite(a);
 const agent=await invite(a,"agent");
 await post(a.base+"provision",a.key,{thread:"project"});
 fs.writeFileSync("/tmp/trial",JSON.stringify({a,b,unused,agent,fa,fb,profile}),{mode:0o600});
 console.log("PASS ready for agent pairing");
}
run().catch(e=>{console.error("FAILED",step,e.name,e.message.split("\n")[0].slice(0,48).replace(/[A-Za-z0-9-]{24,}/g,"[redacted]"));process.exitCode=1}).finally(async()=>{await ctx?.close();await api?.dispose()});
