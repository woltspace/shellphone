const {request}=require("playwright");
(async()=>{
  const {b}=JSON.parse(require("fs").readFileSync("/tmp/trial"));
  const api=await request.newContext({ignoreHTTPSErrors:true});
  async function fresh(){
  const result=await api.post(b.base+"invite",{headers:{Authorization:"Bearer "+b.key},data:{role:"person"}});
  const token=(await result.json()).link.split("#")[1];
  const join=await api.post(b.base+"join",{headers:{Authorization:"Bearer "+token,"X-Join-Role":"person"},data:{}});
  const raw=join.headers()["set-cookie"].split(";")[0];
  return raw;
  }
  const idle=await fresh(), active=await fresh();
  const check=async raw=>api.get(b.base+"me",{headers:{Cookie:raw}});
  const pause=ms=>new Promise(r=>setTimeout(r,ms));
  if((await check(active)).headers()["set-cookie"])throw Error();
  await pause(2200);
  const renewed=await check(active);
  if(renewed.status()!==200 || !renewed.headers()["set-cookie"]?.includes("Max-Age=4"))throw Error();
  await pause(2300);
  if((await check(idle)).status()!==401 || (await check(active)).status()!==200)throw Error();
  await pause(3000);
  if((await check(active)).status()!==200)throw Error();
  console.log("PASS renewal throttle, idle expiry, sliding renewal, active guest past former deadline (4s/7s test clock)");
  await api.dispose()
})().catch(()=>{console.error("expiry test failed");process.exitCode=1});
