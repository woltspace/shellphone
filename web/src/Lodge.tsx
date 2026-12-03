// A lodge phone on a wide screen: the lodge's dark rail down the left, and a home to land on when no chat is open.
// The same panes as on a phone (chats, a chat, a board or page), only more of them side by side.
import { Home as HomeIcon, Hammer, Menu as MenuIcon, MessageCircle, Plus } from "lucide-react";
import { woltFace } from "./Message";
import type { State } from "./room";
import { preview, type Chat } from "./Home";
import { LodgeScene } from "./LodgeScene";
import { QUOTES } from "./lodgeArt";
import { useEffect, useState } from "react";

export function Rail({ home, waiting, onHome, onMessages, onNew, onApps, onMenu }: { home: boolean; waiting: number; onHome: () => void; onMessages: () => void; onNew: () => void; onApps: () => void; onMenu: () => void }) {
  const b = "relative w-11 h-11 grid place-items-center rounded-[10px] border-0 cursor-pointer text-[#e9dfcf] hover:bg-[#3a2a1d] transition-colors";
  return <nav aria-label="Lodge" className="flex-none w-[60px] h-full flex flex-col items-center gap-1.5 py-3 bg-[#18100a]">
    <img src="/room-icon.png" alt="" className="w-9 h-9 rounded-full mb-2" />
    <button type="button" aria-label="Home" title="Home" aria-current={home ? "page" : undefined} onClick={onHome} className={`${b} ${home ? "bg-[#2a1d13]" : "bg-transparent"}`}><HomeIcon size={20} /></button>
    <button type="button" aria-label={waiting ? `Messages: ${waiting} waiting on you` : "Messages"} title="Messages" aria-current={home ? undefined : "page"} onClick={onMessages} className={`${b} ${home ? "bg-transparent" : "bg-[#2a1d13]"}`}>
      <MessageCircle size={20} />{waiting > 0 && <span className="absolute -top-0.5 -right-0.5 min-w-4 h-4 px-1 rounded-full bg-acc text-white font-mono font-semibold text-[10px] leading-4 text-center">{waiting}</span>}</button>
    <button type="button" aria-label="New chat" title="New chat" onClick={onNew} className={`${b} bg-transparent`}><Plus size={20} /></button>
    <button type="button" aria-label="Apps" title="Apps" onClick={onApps} className={`${b} bg-transparent`}><Hammer size={19} /></button>
    <button type="button" aria-label="Menu" title="Menu" onClick={onMenu} className={`${b} bg-transparent mt-auto`}><MenuIcon size={20} /></button>
  </nav>;
}

// the lodge's own greetings, by the hour
const greeting = () => { const h = new Date().getHours(); return h < 6 ? "the lodge never sleeps." : h < 12 ? "good morning." : h < 18 ? "the lodge" : "evening in the lodge."; };

// a line of lodge lore under the greeting, a new one every few seconds
function Quote() {
  const [i, setI] = useState(() => Math.floor(Math.random() * QUOTES.length)), [on, setOn] = useState(true);
  useEffect(() => { let swap = 0; const t = window.setInterval(() => { setOn(false); swap = window.setTimeout(() => { setI(Math.floor(Math.random() * QUOTES.length)); setOn(true); }, 400); }, 8000);
    return () => { clearInterval(t); clearTimeout(swap); }; }, []);
  return <p className="relative z-[1] m-0 mt-5 px-4 py-2.5 rounded-[10px] border border-line bg-[#f5f1e8cc] font-mono text-[12.5px] text-[#5c4d3c] transition-opacity duration-300" style={{ opacity: on ? 1 : 0 }}>» {QUOTES[i]}</p>;
}

export function LodgeHome({ state, chats, onOpen }: { state: State; chats: Chat[]; onOpen: (id: string) => void }) {
  const waiting = chats.filter((c) => c.fresh && c.last.kind === "wolt");
  const busy = Object.keys(state.working || {});
  const shown = waiting.slice(0, 6), names = (c: Chat) => c.group ? c.group.join(", ") : c.wolt;
  const line = [waiting.length ? `${waiting.length} ${waiting.length === 1 ? "chat waits" : "chats wait"} on you` : "nothing waits on you",
    busy.length ? `${busy.length} ${busy.length === 1 ? "wolt is" : "wolts are"} working` : ""].filter(Boolean).join(" · ");
  return <div className="relative flex-1 h-full overflow-hidden flex flex-col items-center px-8 bg-[#ede8de]">
    <LodgeScene />
    <h1 className="lodge-title relative z-[1] mt-[11vh] mb-1.5 text-[44px] leading-[1.1] text-ink text-center">{greeting()}</h1>
    <p className="relative z-[1] m-0 mb-6 text-[15px] text-[#5c4d3c]">{line}</p>
    <div className="relative z-[1] w-full max-w-[720px] grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] items-start gap-3">
      {shown.map((c) => <button key={c.id} type="button" onClick={() => onOpen(c.id)}
        className="block w-full min-w-0 text-left rounded-[14px] border border-line bg-panel px-3.5 py-3 cursor-pointer shadow-[0_1px_2px_#3025180d,0_4px_14px_#3025180a] hover:border-acc transition-colors">
        <span className="block font-mono font-semibold text-[10.5px] tracking-[.1em] uppercase text-[#c98b2a]">waiting on you</span>
        <span className="flex items-center gap-2 mt-1.5"><img src={woltFace(c.group ? c.group[0] : c.wolt)} alt="" className="pixel w-7 h-7 flex-none" />
          <b className="min-w-0 truncate font-mono text-[13px]">{names(c)}</b></span>
        <span className="mt-1 text-[13px] leading-snug text-[#5c4d3c] line-clamp-2 break-words">{preview(c.last).slice(0, 200)}</span>
      </button>)}
      {busy.filter((w) => !shown.some((c) => c.wolt === w)).slice(0, Math.max(0, 6 - shown.length)).map((w) => { const c = chats.find((x) => x.wolt === w);
        return <button key={w} type="button" disabled={!c} onClick={() => c && onOpen(c.id)}
          className="block w-full min-w-0 text-left rounded-[14px] border border-line bg-panel px-3.5 py-3 cursor-pointer disabled:cursor-default shadow-[0_1px_2px_#3025180d,0_4px_14px_#3025180a] enabled:hover:border-acc transition-colors">
          <span className="block font-mono font-semibold text-[10.5px] tracking-[.1em] uppercase text-[#3a6644]">working</span>
          <span className="flex items-center gap-2 mt-1.5"><img src={woltFace(w)} alt="" className="pixel w-7 h-7 flex-none" /><b className="min-w-0 truncate font-mono text-[13px]">{w}</b></span>
          <span className="mt-1 text-[13px] leading-snug text-[#5c4d3c] line-clamp-2 break-words">{(state.status?.[w]?.now || "on something").slice(0, 200)}</span>
        </button>; })}
    </div>
    <Quote />
  </div>;
}
