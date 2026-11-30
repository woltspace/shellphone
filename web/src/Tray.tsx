// A lodge phone's ⚡ tray: everything you can do with this chat's wolt, as tiles, so nothing has to be typed.
// Tiles open sheets and panels on the phone; the / commands still work while they're familiar.
import { useEffect, useState, type ReactNode } from "react";
import { ChevronLeft, CircleHelp, ExternalLink, LayoutGrid, ListTodo, MessagesSquare, Plus, Square, X } from "lucide-react";

const sheet = "absolute inset-x-0 bottom-0 max-h-[85%] max-w-[640px] mx-auto flex flex-col bg-paper rounded-t-[18px] shadow-[0_-6px_24px_#18100a33] animate-[rise_.22s_cubic-bezier(.2,.8,.2,1)]";

function Sheet({ label, title, onClose, children }: { label: string; title: string; onClose: () => void; children: ReactNode }) {
  return <div className="absolute inset-0 z-[1650]">
    <div onClick={onClose} className="absolute inset-0 bg-[#18100a55] animate-[fadein_.15s_ease-out]" />
    <div role="dialog" aria-label={label} className={sheet}>
      <div className="flex-none px-4 pt-2">
        <div className="w-10 h-[5px] rounded-full bg-line mx-auto mb-1" />
        <div className="flex items-center">
          <b className="flex-1 font-mono text-[13px] text-dim tracking-wide">{title}</b>
          <button type="button" aria-label="Close" onClick={onClose} className="w-9 h-9 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={18} /></button>
        </div>
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto px-4 pb-[calc(16px+env(safe-area-inset-bottom))]">{children}</div>
    </div>
  </div>;
}

export type TrayActs = { onNew: () => void; onSessions: () => void; onStop?: () => void; onApps: () => void; onBoard?: () => void; onHelp: () => void };

export function Tray({ wolt, current, acts, onClose }: { wolt: string; current: string; acts: TrayActs; onClose: () => void }) {
  const [stopping, setStopping] = useState(false);
  const short = current.replace(`${wolt}-`, "").replace(/-[0-9a-f]{6}$/, "");
  const tiles: { id: string; icon: ReactNode; label: string; run?: () => void; warn?: boolean }[] = [
    { id: "new", icon: <Plus size={24} />, label: "New", run: acts.onNew },
    { id: "sessions", icon: <MessagesSquare size={24} />, label: "Sessions", run: acts.onSessions },
    { id: "stop", icon: <Square size={21} />, label: "Stop this", run: acts.onStop && (() => setStopping(true)), warn: true },
    { id: "apps", icon: <LayoutGrid size={24} />, label: "Apps", run: acts.onApps },
    { id: "board", icon: <ListTodo size={24} />, label: "Board", run: acts.onBoard },
    { id: "help", icon: <CircleHelp size={24} />, label: "Help", run: acts.onHelp },
  ];
  return <Sheet label="Tray" title={`${wolt.toUpperCase()}${short ? " · " + short : ""}`} onClose={onClose}>
    {stopping ? <div className="rounded-xl border border-acc bg-white p-3 mt-1">
      <div className="text-[15px]">Stop <b className="font-mono text-acc">{short}</b>?</div>
      <div className="text-[13px] text-dim mt-0.5">The session ends. Your next message here starts a new one.</div>
      <div className="flex gap-2 mt-3">
        <button type="button" onClick={() => setStopping(false)} className="flex-1 h-11 rounded-xl border border-line bg-paper text-ink font-semibold text-[14.5px] cursor-pointer">Keep it</button>
        <button type="button" onClick={acts.onStop} className="flex-1 h-11 rounded-xl border-0 bg-acc text-white font-semibold text-[14.5px] cursor-pointer active:opacity-80">Stop</button>
      </div>
    </div> : <div className="grid grid-cols-3 gap-2.5 mt-1">
      {tiles.map((t) => <button key={t.id} type="button" disabled={!t.run} onClick={t.run}
        className={`flex flex-col items-center justify-center gap-1.5 h-[84px] rounded-2xl border border-line bg-white cursor-pointer active:scale-95 transition-transform disabled:opacity-35 disabled:cursor-default ${t.warn ? "text-acc" : "text-ink"}`}>
        <span className={t.warn ? "text-acc" : "text-acc"}>{t.icon}</span><span className="text-[13px] font-semibold">{t.label}</span>
      </button>)}
    </div>}
    <p className="mt-3 mb-0 text-center text-[12px] text-dim">Typing <b className="font-mono">/</b> still works too.</p>
  </Sheet>;
}

export type LodgeApp = { name: string; description: string; emoji: string; keeper: string; running: boolean; url: string };

export function AppsSheet({ onOpen, onClose }: { onOpen: (a: LodgeApp) => void; onClose: () => void }) {
  const [list, setList] = useState<LodgeApp[] | null>(null), [err, setErr] = useState(false);
  useEffect(() => {
    let on = true;
    fetch("/api/apps").then((r) => r.ok ? r.json() : Promise.reject()).then((d) => { if (on) setList(d.apps || []); }).catch(() => { if (on) setErr(true); });
    return () => { on = false; };
  }, []);
  return <Sheet label="Apps" title="LODGE · APPS" onClose={onClose}>
    {err ? <p className="text-[13px] text-dim">The lodge isn't answering.</p>
      : !list ? <p className="text-[13px] text-dim">…</p>
      : !list.length ? <p className="text-[13px] text-dim">No apps on this lodge yet.</p>
      : <div className="grid grid-cols-2 gap-2.5 mt-1">{list.map((a) => <button key={a.name} type="button" disabled={!a.url} onClick={() => onOpen(a)}
        className="flex flex-col items-start gap-1 p-3 rounded-2xl border border-line bg-white text-left cursor-pointer active:scale-[.97] transition-transform disabled:opacity-45 disabled:cursor-default">
        <span className="flex items-center gap-1.5 w-full"><span className="text-[22px] leading-none">{a.emoji || "🧩"}</span>
          {!a.running && <span className="ml-auto text-[10.5px] font-mono text-dim border border-line rounded px-1">off</span>}</span>
        <b className="font-mono text-[13.5px] truncate w-full">{a.name}</b>
        <span className="text-[12px] text-dim leading-snug line-clamp-2">{a.description || (a.keeper ? a.keeper + "'s app" : "")}</span>
      </button>)}</div>}
  </Sheet>;
}

// an app opened inside the phone: the lodge's page in a panel over the chat, with a way out to the browser
export function AppPanel({ app, onClose }: { app: LodgeApp; onClose: () => void }) {
  const [loaded, setLoaded] = useState(false);
  return <div role="dialog" aria-label={app.name} className="absolute inset-0 z-[1700] flex flex-col bg-paper animate-[rise_.22s_cubic-bezier(.2,.8,.2,1)]">
    <div className="flex-none flex items-center gap-1 px-1.5 pt-[max(6px,env(safe-area-inset-top))] pb-1.5 bg-panel border-b border-line">
      <button type="button" aria-label="Back" onClick={onClose} className="w-10 h-10 grid place-items-center border-0 bg-transparent text-acc cursor-pointer"><ChevronLeft size={24} /></button>
      <span className="text-[18px]">{app.emoji || "🧩"}</span>
      <b className="flex-1 min-w-0 truncate font-mono text-[14px] ml-1">{app.name}</b>
      <a href={app.url} target="_blank" rel="noopener noreferrer" aria-label="Open in browser" className="w-10 h-10 grid place-items-center text-acc"><ExternalLink size={19} /></a>
    </div>
    <div className="relative flex-1 min-h-0">
      {!loaded && <p className="absolute inset-x-0 top-8 text-center text-[13px] text-dim">Opening {app.name}…<br />If it stays blank, open it with ↗.</p>}
      <iframe src={app.url} title={app.name} onLoad={() => setLoaded(true)} className="relative w-full h-full border-0 bg-white"
        allow="microphone; camera; clipboard-write; autoplay" />
    </div>
  </div>;
}
