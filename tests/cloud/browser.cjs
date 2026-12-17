const {chromium} = require("playwright");
const assert = require("node:assert/strict");
(async()=>{
  const base="http://127.0.0.1:8787/r/"+crypto.randomUUID()+"/";
  async function post(route,key,data={}) {
    const res=await fetch(base+route,{method:"POST",headers:{Authorization:"Bearer "+key},body:JSON.stringify(data)});
    assert.equal(res.status,200);
    return res.json();
  }
  const {key}=await post("init","fixture-only");
  const browser=await chromium.launch();
  try {
    const pages=[];
    for (let i=0;i<2;i++) {
      const {link}=await post("invite",key,{role:"person"});
      const page=await browser.newPage({viewport:{width:390,height:844}});
      page.setDefaultTimeout(5000);
      await page.goto(link);
      assert.equal(page.url(),base);
      await page.getByText("Join",{exact:true}).click();
      await page.locator("input").waitFor();
      pages.push(page);
    }
    const [first,second]=pages;
    await first.locator("input").fill("Hello room");
    await first.getByText("Send",{exact:true}).click();
    await first.getByText(/Hello room/).waitFor();
    await second.getByText("Refresh messages").click();
    await second.getByText(/Hello room/).waitFor();
    await second.reload();
    await second.getByText("Join",{exact:true}).waitFor();
    console.log("PASS Chromium, two separate mobile-size contexts, cleared fragment, join, send, refresh, reload logout");
  } finally {await browser.close()}
})().catch(error=>{console.error(error.message);process.exitCode=1});
