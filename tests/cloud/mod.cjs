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
(async()=>{
 api=await request.newContext({ignoreHTTPSErrors:true});
 const a=await room(fs.readFileSync(0,"utf8").trim().split("=")[1]);
 await post(a.base+"provision",a.key,{thread:"chat"});
 const h=await open(), g=await ctx.browser().newPage({ignoreHTTPSErrors:true});
 const click=(p,name)=>p.getByRole("button",{name,exact:true}).click({timeout:4000});
 async function enter(p,role){
   await p.goto(await invite(a,role));
   await click(p,"Join");await p.waitForTimeout(550);
 }
 await enter(h,"host");await enter(g,"person");
 const me=async()=>g.request.get(a.base+"me");
 const id=(await (await me()).json()).id;
 check(id && !await g.getByRole("button",{name:"People"}).count(),"guest");
 check((await g.request.post(a.base+"people",{headers:{Origin:origin},data:{action:"list"}})).status()===403,"unauthorized");
 await click(h,"People");await click(h,"Remove");await h.getByText("No active or blocked guests.").waitFor();
 check((await me()).status()===401,"boot");
 await enter(g,"person");check((await (await me()).json()).id===id,"stable identity");
 await click(h,"Refresh");await click(h,"Block");await h.getByText("Unblock").waitFor();
 check((await me()).status()===401,"block");
 const token=(await invite(a)).split("#")[1];
 const join=()=>g.request.post(a.base+"join",{headers:{...auth(token),"X-Join-Role":"person"},data:{}});
 check((await join()).status()===403,"blocked rejoin");
 await click(h,"Unblock");await h.getByText("No active or blocked guests.").waitFor();
 check((await join()).status()===200,"unblocked");
 console.log("PASS host People UI, guest denied, remove, stable rejoin, block, invite denied, unblock");
 await g.close()
})().catch(e=>{console.error(e.message.slice(0,240));process.exitCode=1}).finally(async()=>{await ctx?.close();await api?.dispose()})
