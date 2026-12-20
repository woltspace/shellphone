import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./index.css";

// `room.py serve --dev` lets the address pick who you are: ?as=EMAIL (only ever on your own computer)
const as = new URLSearchParams(location.search).get("as");
if (as) document.cookie = "as=" + encodeURIComponent(as) + "; path=/; SameSite=Strict";

import { hosted } from "./hosted";
const root=createRoot(document.getElementById("root")!);
const hostInvite=location.hash.startsWith("#host.");
const invite=location.hash.slice(hostInvite?6:1);
if(hosted && /^[0-9a-f-]{72}$/.test(invite)){
  history.replaceState(null,"",location.pathname);
  root.render(<main style={{padding:"10vh 8vw",maxWidth:"36rem",margin:"auto"}}>
    <h1>Join Shellphone</h1><p>Everyone in this room can read the chat and files. The host and Cloudflare can access them too.</p>
    <button style={{background:"#174d42",color:"white",padding:"12px 24px",borderRadius:12}} onClick={async e=>{
      e.currentTarget.disabled=true;
      try{
        const r=await fetch("join",{method:"POST",headers:{"X-Join-Role":hostInvite?"host":"person",Authorization:"Bearer "+invite},body:"{}"});
        if(r.ok)return location.replace(location.pathname);
      }catch{}
      root.render(<p>Couldn’t join. Ask the host for a fresh invite.</p>);
    }}>Join</button></main>);
}else root.render(<App />);
if(hosted) addEventListener("hashchange",()=>{
  if(/^#(?:host\.)?[a-f0-9-]{72}$/.test(location.hash)) location.reload();
});
