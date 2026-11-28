// A lodge phone: the wolt's status is the chat's subtitle, the line under its name in the top bar (like "online" in
// Telegram): what it's on now, and how many things wait on you. Tap it: a board drops down with what it's waiting on
// you for (answers you tap, sent as your message with the question quoted above it, so the wolt knows which one) and
// what's next. The wolt keeps it itself (wolt/site/status.json); the room reads it and sends words only.
import { useEffect, useState } from "react";
import { X } from "lucide-react";

export type Status = { now: string; waiting: { ask: string; choices: string[] }[]; next: string[] };

// hidden: on this phone, until the wolt says something new (its status changes) or you tap the line to bring it back
const said = (w: string, s: Status) => w + ":" + JSON.stringify(s);
const hiddenNow = (w: string, key: string) => { try { return localStorage.getItem("status-cleared:" + w) === key; } catch { return false; } };
const ago = (t?: number) => { if (!t) return ""; const s = Date.now() / 1000 - t; return s < 60 ? "active now" : s < 3600 ? `active ${Math.floor(s / 60)}m ago` : s < 86400 ? `active ${Math.floor(s / 3600)}h ago` : "active " + new Date(t * 1000).toLocaleDateString(undefined, { weekday: "short" }); };

export function StatusLine({ wolt, status, answer, lastAt }: { wolt: string; status: Status; answer: (text: string) => void; lastAt?: number }) {
  const key = said(wolt, status), [hidden, setHidden] = useState(() => hiddenNow(wolt, key)), [open, setOpen] = useState(false);
  useEffect(() => { setHidden(hiddenNow(wolt, key)); }, [key]);
  const hide = (on: boolean) => { try { if (on) localStorage.setItem("status-cleared:" + wolt, key); else localStorage.removeItem("status-cleared:" + wolt); } catch { /* private mode: until reload */ } setHidden(on); setOpen(false); };
  const waiting = status.waiting.length;
  if (hidden) return <button type="button" onClick={() => hide(false)} className="block max-w-full truncate -ml-1.5 px-1.5 border-0 bg-transparent text-left text-[12.5px] text-dim cursor-pointer">
    {ago(lastAt) || "status hidden"} · <span className="text-acc">show status</span></button>;
  return <>
    <span className="flex items-center gap-1.5 min-w-0 -ml-1.5 pl-1.5">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex-1 min-w-0 flex items-center gap-1.5 border-0 bg-transparent p-0 text-left cursor-pointer">
        <i className="flex-none w-[7px] h-[7px] rounded-full bg-[#2f9e5b]" />
        <span className="min-w-0 truncate text-[12.5px] text-ink">{status.now || "—"}</span>
        {waiting > 0 && <span className="flex-none rounded-full bg-[#fbf1dc] text-[#9a6b0c] text-[10.5px] font-bold px-1.5 py-px">{waiting} for you</span>}
      </button>
      <button type="button" aria-label="Hide the status" onClick={() => hide(true)} className="flex-none w-6 h-6 -my-1 grid place-items-center rounded-full border-0 bg-transparent text-dim cursor-pointer active:bg-[#18100a14]"><X size={13} /></button>
    </span>
    {/* the board: drops over the chat from the bar, same paper as the bar, so it reads as the bar unfolding */}
    {open && <div className="absolute left-0 right-0 top-full z-20 px-4 pt-1 pb-3 bg-paper border-b border-line shadow-[0_6px_14px_#18100a1a] animate-[fadein_.12s_ease-out]">
      {status.waiting.map((w, i) => <div key={i} className="mb-2.5">
        <div className="text-[13.5px]"><b className="text-[#9a6b0c]">Waiting on you: </b>{w.ask}</div>
        {w.choices.length > 0 && <div className="flex gap-1.5 mt-1.5">{w.choices.map((c, j) => <button key={c} type="button" onClick={() => { answer(`↩ ${w.ask}\n${c}`); setOpen(false); }}
          className={`flex-1 h-9 rounded-[10px] text-[13.5px] font-semibold cursor-pointer active:scale-95 transition-transform ${j === 0 ? "bg-acc text-white border-0" : "bg-white border border-line"}`}>{c}</button>)}</div>}
      </div>)}
      {status.next.length > 0 && <div className="text-[13px] text-dim"><b className="text-ink">Next: </b>{status.next.join(" · ")}</div>}
    </div>}
  </>;
}
