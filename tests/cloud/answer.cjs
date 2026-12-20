const {chromium}=require("playwright"),fs=require("fs");
(async()=>{
 const b=await chromium.launch(),p=await b.newPage({ignoreHTTPSErrors:true,viewport:{width:390,height:844}});
 p.setDefaultTimeout(6000);
 try{
 const {a}=JSON.parse(fs.readFileSync("/tmp/trial"));
 const link=(await (await p.request.post(a.base+"invite",{headers:{Authorization:"Bearer "+a.key},data:{role:"person"}})).json()).link;
 await p.goto(link); await p.getByRole("button",{name:"Join",exact:true}).click();
 await p.getByText("Welcome to Shellphone",{exact:false}).first().click();
 await p.getByText("fixture answer",{exact:true}).last().waitFor();
 console.log("PASS catch-up answer in thread");
 await p.locator("input[type=file]").last().setInputFiles({name:"check.txt",mimeType:"text/plain",buffer:Buffer.from("trial file")});
 await p.locator("textarea").last().fill("sent live");
 await p.getByRole("button",{name:"Send",exact:true}).last().click();
 await p.getByText("fixture answer",{exact:true}).nth(1).waitFor();
 const r=await p.request.get(a.base+"stream?thread=chat&offset=-1");
 const rows=await r.json(),f=rows.find(x=>x.body==="sent live").files[0];
 if((await (await p.request.get(a.base+"download?id="+f.id)).text())!=="trial file")throw Error("file");
 if(rows.filter(x=>x.body==="fixture answer").length!==2)throw Error("duplicate");
 console.log("PASS browser upload, file bytes, live bell reply in thread");
 }finally{await b.close()}
})().catch(e=>{console.log(e.message.slice(0,210));process.exitCode=1})
