import type { Msg } from "./room";
export const hosted = /^\/r\/[a-f0-9]{64}\/$/.test(location.pathname);
const base = location.origin + location.pathname;
let host=false;
let me = "", offset = "-1";
const messages = new Map<string,Msg>();
const people = new Set<string>(), agents = new Set<string>();
async function api(path:string, init?:RequestInit) {
  const res = await fetch(base+path,{cache:"no-store",...init});
  if(res.status===401 || res.status===404) {
    document.body.textContent="Room unavailable. Ask the host for a fresh invitation.";
    throw Error("Access ended");
  }
  if(!res.ok) throw Error("Room returned "+res.status);
  return res;
}
export function subscribe(kick:()=>void) {
  let closed=false, timer=0, socket:WebSocket;
  function open(){
    socket=new WebSocket(base.replace(/^https:/,"wss:")+"bell");
    socket.onopen=()=>kick(); socket.onmessage=e=>{if(JSON.parse(e.data).revoked)location.reload();else kick()};
    socket.onclose=e=>{if(!closed && ![4003,4008].includes(e.code)) timer=window.setTimeout(open,3000); if(!closed)kick()};
  }
  open();
  document.addEventListener("visibilitychange",kick);
  return ()=>{closed=true;clearTimeout(timer);socket.close();document.removeEventListener("visibilitychange",kick)};
}
let reads=Promise.resolve();
function refresh(){
  reads=reads.catch(()=>{}).then(async()=>{
    if(!me){const member=await (await api("me")).json();me=member.id;host=member.role==="host"; people.add(me)}
    const r=await api("stream?thread=chat&offset="+encodeURIComponent(offset));
    for(const row of await r.json()){
      const {sender,role,cid,body,at,files,reply}=row;
      const id=sender+"-"+cid;
      if(messages.has(id))continue;
      const agent=role==="agent";
      (agent?agents:people).add(sender);
      messages.set(id,{id,cid:sender===me?cid:undefined,n:messages.size+1,at,
        kind:agent?"wolt":"human",email:agent?undefined:sender,wolt:agent?"agent-"+sender.slice(0,6):undefined,
        text:body,thread:reply,files:files?.length?files.map((f:{id:string,name:string,size:number})=>({
          name:f.name,size:f.size,type:"bin",url:base+"download?id="+encodeURIComponent(f.id)
        })):undefined});
    }
    offset=r.headers.get("Stream-Next-Offset")||offset;
  });
  return reads;
}
export async function cloudCall(path:string,init?:RequestInit):Promise<Response>{
  const url=new URL(path,base), q=url.searchParams;
  if(url.pathname==="/api/state"){
    await refresh();
    return Response.json({me,host:host?me:undefined,title:"Shellphone",news:true,working:{},seen:{},tabs:[],reactions:{},
      members:{people:[...people].map(email=>({email,name:"Guest "+email.slice(0,6),color:"#186452"})),
        wolts:[...agents].map(id=>({wolt:"agent-"+id.slice(0,6),creature:"raccoon",owner:"host"}))},
      messages:[...messages.values()].filter(m=>m.n>Number(q.get("after")))});
  }
  if(!["/api/messages","/api/files"].includes(url.pathname))return new Response(null,{status:501});
  const data=typeof init?.body==="string"?JSON.parse(init.body):Object.fromEntries(q);
  const files=[];
  if(init?.body instanceof Blob){
    let start=0;
    for(const [i,name] of q.getAll("name").entries()){
      const size=Number(q.getAll("size")[i]);
      const upload=await api("upload?thread=chat",{method:"POST",body:init.body.slice(start,start+size)});
      files.push({name,size,id:(await upload.json()).file}); start+=size;
    }
  }
  await api("stream",{method:"POST",body:JSON.stringify({thread:"chat",cid:data.cid,body:data.text||"",reply:data.thread,files})});
  await refresh();
  const msg=messages.get(me+"-"+data.cid);
  return msg?Response.json(msg):new Response(null,{status:503});
}
