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
 await post(a.base+"stream",a.key,{thread:"chat",body:"Welcome to Shellphone"});
 const agent=await invite(a,"agent");
 fs.writeFileSync("/tmp/trial",JSON.stringify({a,agent}),{mode:0o600});
 const p=await open();
 p.on("pageerror",e=>console.log(e.message.slice(0,130)));
 p.on("response",r=>{if(r.status()>=400) console.log(r.status(),new URL(r.url()).pathname.split("/").pop())});
 await p.goto(await invite(a));
 await p.getByRole("button",{name:"Join",exact:true}).click();
 await p.waitForTimeout(1300);
 await p.getByText("Welcome to Shellphone",{exact:false}).first().click();
 const box=p.locator("textarea").last();
 await box.fill("hello from phone");
 await box.press("Enter");
 await p.waitForTimeout(700);
 await p.close(); const fresh=await ctx.newPage(); await fresh.goto(a.base);
 await fresh.getByText("Welcome to Shellphone",{exact:false}).first().click();
 await fresh.getByText("hello from phone",{exact:true}).first().waitFor();
 console.log("PASS join and persisted message");
})().catch(e=>{console.error(e.message.slice(0,220));process.exitCode=1}).finally(async()=>{await ctx?.close();await api?.dispose()});
