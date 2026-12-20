const {request}=require("playwright");
const fs=require("fs");
const origin="https://127.0.0.1:8787";
const expect=(v,msg)=>{if(!v)throw new Error(msg)};
(async()=>{
 const setup=fs.readFileSync(0,"utf8").trim().split("=")[1];
 const context=()=>request.newContext({ignoreHTTPSErrors:true,extraHTTPHeaders:{Origin:origin}});
 const admin=await context(), writer=await context();
 const auth=key=>({Authorization:"Bearer "+key});
 const {base,key}=await (await admin.post(origin+"/rooms",{headers:auth(setup),data:{}})).json();
 const post=async(path,data={})=>{
   const res=await admin.post(base+path,{headers:auth(key),data});
   expect(res.ok(),path+" "+res.status());return res
 };
 await post("provision");
 async function join(){
   const cli=await context();
   const {link}=await (await post("invite",{role:"person"})).json();
   const {id}=await (await cli.post(base+"join",{headers:{...auth(link.split("#")[1]),"X-Join-Role":"person"},data:{}})).json();
   expect(id,"join");return {cli,id}
 }
 const chat=await join();
 for(const action of ["normal","revoke","delete"]){
   const {cli,id}=await join();
   let done=false;
   const upload=cli.post(base+"upload",{data:Buffer.alloc(1024*1024,97)}).then(r=>{done=true;return r});
   const stop=Date.now()+4000;
   while(true){
     const state=await (await admin.get(base+"me",{headers:auth(key)})).json();
     if(state.saving)break;
     expect(!done && Date.now()<stop,"missed delayed storage window");
     await new Promise(r=>setTimeout(r,15));
   }
   const start=Date.now();
   const sent=await chat.cli.post(base+"stream",{data:{body:action}});
   const rows=await (await chat.cli.get(base+"stream?offset=-1")).json();
   expect(sent.ok() && rows.at(-1).body===action && !done,"chat blocked");
   console.log("PASS second guest send + read while 1 MiB upload pending",action,Date.now()-start,"ms");
   if(action==="revoke")await post("revoke",{id});
   let deletion;
   if(action==="delete"){
     deletion=post("delete");
     await new Promise(r=>setTimeout(r,150));
     expect(!done && (await chat.cli.get(base+"me")).status()===410,"room did not close during upload");
   }
   const result=await upload;
   expect(result.status()===({normal:200,revoke:401,delete:410})[action],action+" upload "+result.status());
   if(action==="normal"){
     const file=(await result.json()).file;
     expect((await (await chat.cli.get(base+"download?id="+file)).body()).length===1048576,"file contents");
   }
   if(action==="revoke"){
     const after=await (await admin.get(base+"me",{headers:auth(key)})).json();
     expect(after.stored===1,"revoked upload left an object");
     console.log("PASS only the first valid file remains after revocation");
   }
   if(deletion)await deletion;
   console.log("PASS upload response",action,result.status());
   await cli.dispose()
 }
 await chat.cli.dispose();await admin.dispose();await writer.dispose();
})().catch(e=>{console.error("FAILED",e.message.split("\n")[0].slice(0,50));process.exitCode=1})
