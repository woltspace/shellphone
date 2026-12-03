// A lodge phone: the wolt's status is the chat's subtitle, the line under its name in the top bar (like "online" in
// Telegram): what it's on now, and how many things wait on you. Tap it: a board drops down with what it's waiting on
// you for (answers you tap, sent as your message with the question quoted above it, so the wolt knows which one) and
// what's next. The wolt keeps it itself (wolt/site/status.json); the room reads it and sends words only.
import { useEffect, useRef, useState } from "react";
import { ChevronRight, LayoutDashboard, X } from "lucide-react";
import { linkOf, sayOf, sealed } from "./pages.js";
import { LinkAsk } from "./Page";

export type Status = { now: string; waiting: { ask: string; choices: string[] }[]; next: string[]; live?: string[]; board?: string };
// the board's history: what the room wrote down when the wolt's status changed, and your answers from the chat
export type Event = { at: number; kind: "now" | "asked" | "shipped" | "you"; text: string; ask?: string };

// hidden: on this phone, until the wolt says something new (its status changes) or you tap the line to bring it back
const said = (w: string, s: Status) => w + ":" + JSON.stringify(s);
const hiddenNow = (w: string, key: string) => { try { return localStorage.getItem("status-cleared:" + w) === key; } catch { return false; } };
const ago = (t?: number) => { if (!t) return ""; const s = Date.now() / 1000 - t; return s < 60 ? "active now" : s < 3600 ? `active ${Math.floor(s / 60)}m ago` : s < 86400 ? `active ${Math.floor(s / 3600)}h ago` : "active " + new Date(t * 1000).toLocaleDateString(undefined, { weekday: "short" }); };

export function StatusLine({ wolt, status, answer, lastAt, onBoard }: { wolt: string; status: Status; answer: (text: string) => void; lastAt?: number; onBoard?: () => void }) {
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
      {onBoard && <button type="button" aria-label={`${wolt}'s board`} onClick={() => { setOpen(false); onBoard(); }}
        className="flex-none h-6 -my-1 inline-flex items-center gap-1 rounded-full border border-line bg-white px-2 text-[11.5px] font-semibold text-acc cursor-pointer active:scale-95 transition-transform"><LayoutDashboard size={12} />Board</button>}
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
      {onBoard && <button type="button" onClick={() => { setOpen(false); onBoard(); }}
        className="w-full flex items-center justify-between mt-2.5 pt-2.5 border-0 border-t border-dashed border-line bg-transparent text-acc font-semibold text-[13.5px] cursor-pointer">
        <span>📋 Board &amp; history</span><ChevronRight size={16} /></button>}
    </div>}
  </>;
}

// The wolt's own board: a page it keeps on its site for you (anything it wants to show: what needs you, pull requests,
// tables, pictures), opened sealed like any page. A button in it can offer an answer (data-say): the words are shown
// here first and go into the chat only when you tap Send.
export function WoltBoard({ wolt, face, answer, close, fallback }: { wolt: string; face: string; answer: (text: string) => void; close: () => void; fallback: () => void }) {
  const [html, setHtml] = useState<string | null>(null), [gone, setGone] = useState(false), [ask, setAsk] = useState(""), [say, setSay] = useState("");
  const frame = useRef<HTMLIFrameElement>(null);
  const load = () => fetch(`/api/board?wolt=${encodeURIComponent(wolt)}`).then((r) => r.ok ? r.json() : Promise.reject()).then((d) => { setHtml(sealed(d.html || "")); setGone(false); }).catch(() => setGone(true));
  useEffect(() => { load(); }, [wolt]);
  useEffect(() => {
    const hear = (e: MessageEvent) => {
      const d = e.data;
      if (!frame.current || e.source !== frame.current.contentWindow || !d || d.shellphone !== 1) return;  // only this board's frame
      const link = linkOf(d), words = sayOf(d);
      if (link) setAsk(link); else if (words) setSay(words);
    };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    addEventListener("message", hear); addEventListener("keydown", key);
    return () => { removeEventListener("message", hear); removeEventListener("keydown", key); };
  }, []);
  return <div role="dialog" aria-label={`${wolt}'s board`} className="fixed inset-0 z-[2900] flex flex-col bg-paper animate-[rise_.2s_cubic-bezier(.2,.8,.2,1)]">
    <div className="flex-none flex items-center gap-2.5 border-b border-line bg-panel px-4 pb-2 pt-[max(10px,env(safe-area-inset-top))]">
      <img src={face} alt="" className="pixel w-9 h-9 flex-none" />
      <div className="min-w-0 flex-1"><div className="truncate text-base font-semibold">{wolt}'s board</div>
        <div className="truncate font-mono text-[11px] text-dim">kept by {wolt} for you</div></div>
      <button type="button" onClick={load} className="flex-none h-8 px-2.5 rounded-full border border-line bg-white text-[12px] font-semibold text-dim cursor-pointer">Refresh</button>
      <button type="button" onClick={fallback} className="flex-none h-8 px-2.5 rounded-full border border-line bg-white text-[12px] font-semibold text-dim cursor-pointer">History</button>
      <button type="button" aria-label="Close the board" onClick={close} className="grid h-10 w-10 flex-none place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={22} /></button>
    </div>
    {html !== null ? <iframe ref={frame} title={`${wolt}'s board`} srcDoc={html} sandbox="allow-scripts" referrerPolicy="no-referrer" allow="" className="min-h-0 flex-1 border-0 bg-white" />
      : <div className="flex-1 grid place-items-center font-mono text-sm text-dim">{gone ? "No board to show right now." : "…"}</div>}
    <div className="flex-none px-4 py-1.5 border-t border-line text-center font-mono text-[10.5px] text-dim">🔒 Sealed, like any page a wolt sends: it can't read the chat, your phone or the internet.</div>
    {say && <div className="fixed inset-0 z-[3000] flex items-end justify-center" onClick={() => setSay("")}>
      <div className="absolute inset-0 bg-[#18100a40] animate-[fadein_.12s_ease-out]" />
      <div role="dialog" aria-label="Send this?" onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-[480px] m-2 mb-[max(8px,env(safe-area-inset-bottom))] rounded-2xl bg-paper border border-line p-4 shadow-[0_12px_40px_#18100a40] animate-[rise_.18s_cubic-bezier(.2,.8,.2,1)]">
        <div className="text-[13px] text-dim">Send to {wolt}, as your message</div>
        <div className="mt-1 text-[16px] font-semibold whitespace-pre-wrap break-words max-h-[40vh] overflow-auto">{say}</div>
        <div className="flex gap-2 mt-3.5">
          <button type="button" onClick={() => setSay("")} className="flex-1 h-11 rounded-xl border border-line bg-white text-[15px] font-semibold cursor-pointer">Cancel</button>
          <button type="button" onClick={() => { const t = say; setSay(""); answer(t); close(); }} className="flex-1 h-11 rounded-xl border-0 bg-acc text-white text-[15px] font-semibold cursor-pointer">Send</button>
        </div>
      </div>
    </div>}
    {ask && <LinkAsk url={ask} close={() => setAsk("")} />}
  </div>;
}

const DOT: Record<Event["kind"], string> = { now: "#2f9e5b", asked: "#d99a1e", you: "#c4531e", shipped: "#3b6ea8" };
const clock = (t: number) => new Date(t * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const dayOf = (t: number) => { const d = new Date(t * 1000), now = new Date(), y = new Date(now); y.setDate(now.getDate() - 1);
  return d.toDateString() === now.toDateString() ? "Today" : d.toDateString() === y.toDateString() ? "Yesterday" : d.toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" }); };

// The board, full screen over the chat: Now (what it's on, what waits on you, next, what's live) and History (a timeline).
// historyOnly: the wolt has a board page of its own (WoltBoard), so this is only its timeline
export function StatusBoard({ wolt, face, status, history, answer, close, historyOnly }: {
  wolt: string; face: string; status: Status; history: Event[] | null; answer: (text: string) => void; close: () => void; historyOnly?: boolean;
}) {
  const [tab, setTab] = useState<"now" | "history">(historyOnly ? "history" : "now");
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === "Escape") close(); }; addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, []);
  const card = "bg-white border border-line rounded-[14px] px-3 py-2.5 mb-2.5 text-[14px]", h = "m-0 mb-1 font-mono font-semibold text-[11px] tracking-[.08em] uppercase text-dim";
  const days: [string, Event[]][] = [];
  for (const e of history || []) { const d = dayOf(e.at); if (days.at(-1)?.[0] === d) days.at(-1)![1].push(e); else days.push([d, [e]]); }
  return <div role="dialog" aria-label={`${wolt}'s board`} className="fixed inset-0 z-[2800] flex flex-col bg-paper animate-[rise_.22s_cubic-bezier(.2,.8,.2,1)]">
    <div className="flex-none pt-[env(safe-area-inset-top)] bg-panel border-b border-line px-4 pb-2.5">
      <div className="flex items-center gap-2.5 pt-2.5">
        <img src={face} alt="" className="pixel w-9 h-9 flex-none" />
        <div className="min-w-0 flex-1"><div className="font-semibold text-[16px] truncate">{wolt}'s board{historyOnly ? " · history" : ""}</div><div className="text-[12px] text-dim">kept by {wolt}</div></div>
        <button type="button" aria-label="Close the board" onClick={close} className="w-10 h-10 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={22} /></button>
      </div>
      {!historyOnly && <div className="flex mt-2.5 p-[3px] rounded-[10px] bg-[#18100a0d]">
        {(["now", "history"] as const).map((t) => <button key={t} type="button" onClick={() => setTab(t)}
          className={`flex-1 h-8 rounded-lg border-0 text-[13px] font-semibold cursor-pointer ${tab === t ? "bg-white text-ink shadow-[0_1px_3px_#18100a22]" : "bg-transparent text-dim"}`}>{t === "now" ? "Now" : "History"}</button>)}
      </div>}
    </div>
    <div className="flex-1 overflow-y-auto px-4 pt-3 pb-[max(20px,env(safe-area-inset-bottom))]">
      {tab === "now" ? <>
        <div className={card}><p className={h}><span className="text-[#2f9e5b]">●</span> Now</p>{status.now || "—"}</div>
        {status.waiting.length > 0 && <div className={card + " border-[#ecd9a8]"}><p className={h + " !text-[#9a6b0c]"}>Waiting on you · {status.waiting.length}</p>
          {status.waiting.map((w, i) => <div key={i} className={i ? "mt-3" : ""}>{w.ask}
            {w.choices.length > 0 && <div className="flex gap-1.5 mt-1.5">{w.choices.map((c, j) => <button key={c} type="button" onClick={() => { answer(`↩ ${w.ask}\n${c}`); close(); }}
              className={`flex-1 h-9 rounded-[10px] text-[13.5px] font-semibold cursor-pointer active:scale-95 transition-transform ${j === 0 ? "bg-acc text-white border-0" : "bg-white border border-line"}`}>{c}</button>)}</div>}</div>)}</div>}
        {status.next.length > 0 && <div className={card}><p className={h}>Next</p><ul className="m-0 pl-[18px] list-disc">{status.next.map((n) => <li key={n}>{n}</li>)}</ul></div>}
        {(status.live?.length || 0) > 0 && <div className={card}><p className={h}>Live</p><ul className="m-0 pl-[18px] list-disc">{status.live!.map((n) => <li key={n}>{n}</li>)}</ul></div>}
      </> : history === null ? <p className="text-center text-dim font-mono text-xs mt-8">…</p>
        : !history.length ? <p className="text-center text-dim text-[14px] mt-8">Nothing yet. Every change to {wolt}'s status shows up here.</p>
        : <>{days.map(([d, list]) => <div key={d}>
            <div className="font-mono font-semibold text-[11px] tracking-[.06em] uppercase text-dim mt-2 mb-1.5">{d}</div>
            <div className="ml-1.5 pl-3.5 border-l-2 border-line">
              {list.map((e, i) => <div key={i} className="relative mb-3 text-[14px]">
                <i className="absolute -left-[22px] top-1 w-3 h-3 rounded-full border-2 border-paper" style={{ background: DOT[e.kind] }} />
                <span className="float-right ml-2 font-mono text-[11.5px] text-dim">{clock(e.at)}</span>
                {e.kind === "now" ? "Now: " : e.kind === "asked" ? "Asked: " : e.kind === "shipped" ? "Live: " : "You: "}
                {e.kind === "you" ? <b>{e.text}</b> : e.text}
                {e.ask && <small className="block text-dim text-[12px]">↩ {e.ask}</small>}
              </div>)}
            </div></div>)}
          <div className="flex gap-3 flex-wrap text-[12px] text-dim mt-2">{(Object.keys(DOT) as Event["kind"][]).map((k) => <span key={k} className="flex items-center gap-1"><i className="w-2.5 h-2.5 rounded-full" style={{ background: DOT[k] }} />{k === "shipped" ? "live" : k}</span>)}</div></>}
    </div>
  </div>;
}
