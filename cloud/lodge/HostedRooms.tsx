import {People} from "./People";
import {useState,useEffect} from "react";
import {send} from "./room";
import {Button} from "./ui/Button";
import {Section} from "./ui/parts";

type HostedRoom={name:string,slug:string};
async function request(action:string,fields:Record<string,string>={}){
  const response=await send("/api/shellphones/hosted",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action,...fields})});
  if(!response?.ok)throw Error("Hosted rooms unavailable. Check the Lodge connection.");
  return response.json();
}
export function HostedRooms(){
  const [rooms,list]=useState<HostedRoom[]>([]), [name,edit]=useState(""), [busy,setBusy]=useState(false);
  const [error,report]=useState(""),[invite,show]=useState("");
  useEffect(()=>{request("list").then(data=>list(data.rooms)).catch(e=>report(e.message))},[]);
  async function act(action:string, slug=""){
    setBusy(true);report("");show("");
    try{
      const result=await request(action,{name,slug});
      if(action==="create"){
        edit("");
        list((await request("list")).rooms);
      }else if(action==="host") location.assign(result.link);
      else show(result.link);
    }catch{report("Couldn’t complete that request. Refresh the list before trying again.")}
    finally{setBusy(false)}
  }
  return <Section title="Hosted rooms">
    <form className="flex gap-2 mt-3" onSubmit={e=>{e.preventDefault();if(!busy && name.trim())void act("create")}}>
      <input className="min-w-0 flex-1 rounded-xl p-3 bg-panel border border-line" value={name} maxLength={48} placeholder="Room name" aria-label="Room name" onChange={e=>edit(e.target.value)}/>
      <Button type="submit" tone="main" disabled={busy||!name.trim()}>New Shellphone</Button>
    </form>
    {error&&<p role="alert">{error}</p>}
    {rooms.map(r=><div key={r.slug} className="flex gap-2 items-center my-3 rounded-card bg-panel p-3 border border-line">
      <strong className="flex-1 min-w-0 break-words">{r.name}</strong>
      <People call={(operation,id)=>request("people",{slug:r.slug,operation,id})}/>
      <Button size="tool" disabled={busy} onClick={()=>act("host",r.slug)}>Open</Button>
      <Button size="tool" disabled={busy} onClick={()=>act("person",r.slug)}>Invite</Button>
    </div>)}
    {invite&&<label>Single-use guest link · 15 minutes<input className="w-full bg-panel p-3" readOnly onFocus={e=>e.target.select()} value={invite}/></label>}
  </Section>
}
