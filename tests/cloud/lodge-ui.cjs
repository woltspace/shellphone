const assert=require("node:assert/strict");
(async()=>{
 const b=await require("playwright").chromium.launch();
 try{
 const p=await b.newPage({viewport:{width:390,height:844},serviceWorkers:"block"});
 p.setDefaultTimeout(4500);
 p.on("pageerror",e=>console.error(e.message.slice(0,120)));
 const click=name=>p.getByRole("button",{name,exact:true}).last().click();
 await p.goto("http://127.0.0.1:"+(process.env.WIRING?9001:9000)+"/?shellphones=1");
 await p.getByLabel("Room name",{exact:true}).first().fill("Brook");
 await click("New Shellphone");
 await p.getByText("Brook",{exact:true}).last().waitFor();
 await click("Invite");
 const link=await p.locator("input[readonly]").last().inputValue();
 const [base,key]=link.split("#");
 const g=await b.newPage({ignoreHTTPSErrors:true});
 const join=await g.request.post(base+"join",{headers:{Authorization:"Bearer "+key,"X-Join-Role":"person"},data:{}});
 assert.equal(join.status(),200);
 const id=(await join.json()).id;
 if(process.env.WIRING){
   assert.ok((await g.request.post(base+"stream",{headers:{Origin:new URL(base).origin},data:{thread:"chat",body:"fixture question"}})).ok());
   let answers=[];for(let i=0;i<25;i++){await p.waitForTimeout(1000);answers=(await (await g.request.get(base+"stream?thread=chat&offset=-1")).json()).filter(x=>x.body==="fixture answer");if(answers.length)break}
   assert.equal(answers.length,1);console.log("PASS auto-pair, supervisor discovery, scripted reply");
 }
 await click("People");
 await p.getByText("Guest "+id.slice(0,6)).waitFor();
 await click("Block");await p.getByText("Unblock",{exact:true}).waitFor();
 assert.equal((await g.request.get(base+"me")).status(),401);
 await click("Unblock");await p.getByText("No active or blocked guests.").waitFor();
 await click("Done");
 await p.reload();await p.getByText("Brook",{exact:true}).last().waitFor();
 console.log("PASS Lodge phone panel create, invite, guest identification, block, 401, unblock, persistent listing");
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,260));process.exitCode=1})
