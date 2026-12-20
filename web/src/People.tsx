import {useRef,useState} from "react";
type Guest={id:string,joined:number,seen:number,blocked:number};
async function room(operation:string,id:string){
  const r=await fetch("people",{method:"POST",body:JSON.stringify({action:operation,id})});
  if(!r.ok)throw Error();
  return r.json();
}
export function People({call=room}:{call?:(operation:string,id:string)=>Promise<{guests:Guest[]}>}){
  const dialog=useRef<HTMLDialogElement>(null);
  const [guests,set]=useState<Guest[]>([]),[busy,wait]=useState(false),[error,report]=useState(false);
  async function act(operation:string,id=""){
    wait(true);report(false);
    try{set((await call(operation,id)).guests)}catch{report(true)}finally{wait(false)}
  }
  return <>
    <button type="button" className="shrink-0 px-2 py-3 font-semibold text-acc" onClick={()=>{dialog.current?.showModal();void act("list")}}>People</button>
    <dialog ref={dialog} className="m-auto rounded-2xl p-5 bg-paper text-left text-base w-[min(94vw,28rem)] max-h-[85dvh] overflow-auto backdrop:bg-black/40">
      <div className="flex items-center justify-between"><strong>Guest access</strong><button onClick={()=>dialog.current?.close()} className="p-2 text-acc">Done</button></div>
      <p className="text-sm my-3">Remove signs a guest out. Block also refuses new invites in this browser. Clearing cookies or switching browsers bypasses the block.</p>
      {error&&<p role="alert">Couldn’t update access. Refresh to check.</p>}
      {guests.map(g=><section className="border-t border-line py-3" key={g.id}>
        <strong>Guest {g.id.slice(0,6)}</strong> {g.blocked?"· Blocked":""}
        <p className="text-xs my-1">Joined {new Date(g.joined).toLocaleDateString()} · Last seen {new Date(g.seen).toLocaleString()}</p>
        <div className="flex gap-3">{(g.blocked?["Unblock"]:["Remove","Block"]).map(label=><button disabled={busy} key={label} className="rounded-xl border border-line px-4 py-3 font-semibold" style={{color:label==="Block"?"#bc4835":undefined}} onClick={()=>void act(label.toLowerCase(),g.id)}>{label}</button>)}</div>
      </section>)}
      {!busy&&!error&&!guests.length&&<p>No active or blocked guests.</p>}
      <button className="text-acc py-3" disabled={busy} onClick={()=>void act("list")}>{busy?"Updating…":"Refresh"}</button>
    </dialog>
  </>;
}
