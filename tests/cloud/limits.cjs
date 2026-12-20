const {chromium,request}=require("playwright"),fs=require("fs"),assert=require("node:assert/strict");
(async()=>{
 const api=await request.newContext({ignoreHTTPSErrors:true});
 const origin="https://127.0.0.1:8787";
 const post=(url,key,data,headers={})=>api.post(url,{headers:{Authorization:"Bearer "+key,...headers},data});
 const setup=fs.readFileSync(0,"utf8").trim().split("=")[1];
 const room=await (await post(origin+"/rooms",setup,{})).json();
 const send=(op,data)=>post(room.base+op,room.key,data);
 await send("provision",{thread:"chat"});
 const {link}=await (await send("invite",{role:"host"})).json();
 const b=await chromium.launch();
 try {
 const p=await b.newPage({ignoreHTTPSErrors:true});
 p.setDefaultTimeout(6000);
 await p.goto(link);
 await p.getByRole("button",{name:"Join",exact:true}).click();
 await p.waitForFunction(()=>!location.hash && document.body.innerText.includes("Shellphone")&&!document.body.innerText.includes("Join Shellphone"));
 assert.equal(await p.evaluate(async()=>(await (await fetch("me")).json()).role),"host");
 assert.equal(await p.evaluate(async()=>(await fetch("invite",{method:"POST",body:JSON.stringify({role:"person"})})).status),200);
 assert.equal(await p.evaluate(async()=>(await fetch("invite",{method:"POST",body:JSON.stringify({role:"agent"})})).status),403);
 console.log("PASS browser host invite and privilege boundary");
 const result=await p.evaluate(async()=>{
    const open=()=>new Promise((resolve,reject)=>{
      const ws=new WebSocket(location.href.replace("https:","wss:").split("#")[0]+"bell");
      ws.onopen=()=>resolve(ws);ws.onerror=reject;
    });
    const first=await open();
    const close=new Promise(resolve=>first.onclose=e=>resolve(e.code));
    await new Promise(resolve=>setTimeout(resolve,100));
    const second=await open(); await open();
    return Promise.race([close,new Promise(resolve=>setTimeout(()=>resolve(0),5000))]);
 });
 assert.equal(result,4008); console.log("PASS oldest socket replaced");
 for(const op of ["join","invite"]){
   let seen=false;
   for(let n=0;n<65&&!seen;n++){
     const r=op==="invite"?await send("invite",{role:"person"}):await post(room.base+"join","invalid",{},{"X-Join-Role":"person"});
     seen=r.status()===429;
   }
   assert(seen); console.log("PASS limit",op);
 }
 assert.equal((await send("delete",{})).status(),200);
 } finally {await b.close();await api.dispose()}
})().catch(e=>{console.error(e.message.slice(0,200));process.exitCode=1});
