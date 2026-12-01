// Starting a chat: what it's about, and who's in, as a row and a switch each (the same sheet as a thread's who's-in).
// Every person starts in, you always are; the room's main agent starts in, and anyone you @tag switches on by itself.
// Start sends the first message and opens the chat; the room then hands it to the agents switched on.
import { useRef, useState } from "react";
import { SendHorizontal, X } from "lucide-react";
import { mix, woltColor, type Ctx, woltFace } from "./Message";
import type { Person, Wolt } from "./room";
import { personAvatar, woltAvatar } from "./sprites";
import { worn } from "./hats";

function Switch({ on, locked, label, flip }: { on: boolean; locked?: boolean; label: string; flip: () => void }) {
  return <button type="button" role="switch" aria-checked={on} disabled={locked} aria-label={label} onClick={flip}
    className={`relative flex-none w-[42px] h-[24px] rounded-full border-0 cursor-pointer transition-colors disabled:opacity-40 disabled:cursor-default ${on ? "bg-[#3aa45b]" : "bg-line"}`}>
    <i className={`absolute top-[3px] w-[18px] h-[18px] rounded-full bg-white shadow transition-all ${on ? "left-[21px]" : "left-[3px]"}`} />
  </button>;
}

export function NewChatSheet({ ctx, people, wolts, main, fallback, host, only, onStart, onClose }: {
  ctx: Ctx; people: Person[]; wolts: Wolt[]; main?: string | null; only?: string;  // only: a DM, that wolt alone
  fallback?: "in" | "out"; host?: string;  // the room's default for a new chat, and its host (who may flip any agent)
  onStart: (text: string, agents: Record<string, boolean>, people: Record<string, boolean>, title: string) => void; onClose: () => void;
}) {
  const [text, setText] = useState(""), [title, setTitle] = useState("");
  const [agents, setAgents] = useState<Record<string, boolean>>(() => Object.fromEntries(wolts.map((w) => [w.wolt, only ? w.wolt === only : w.wolt === main || fallback === "in"])));  // where each agent stands in a new chat
  // the same rights as a thread's switches: the host on every agent, otherwise your own (the room decides; this hides what it would refuse)
  const guest = !!ctx.people.find((p) => p.email === ctx.me)?.guest;
  const may = (w: Wolt) => (!guest && ctx.me === host) || w.owner === ctx.me;
  const [folks, setFolks] = useState<Record<string, boolean>>(() => Object.fromEntries(people.map((p) => [p.email, true])));
  const tagged = (w: string) => new RegExp(`@${w}\\b`, "i").test(text);
  const agentIn = (w: Wolt) => !w.paused && (agents[w.wolt] || tagged(w.wolt));
  const start = () => { const t = text.trim(); if (!t) return; onStart(t, Object.fromEntries(wolts.map((w) => [w.wolt, agentIn(w)])), folks, title.trim()); };
  const sec = "mt-3 mb-0.5 font-mono font-semibold text-[10.5px] tracking-[.08em] uppercase text-dim";
  const row = (key: string, face: string, name: string, color: string | undefined, yes: boolean, note: string, sw: React.ReactNode) =>
    <div key={key} className="flex items-center gap-2.5 py-2 border-t border-line">
      <img src={face} alt="" className={`pixel w-[30px] h-[30px] ${yes ? "" : "grayscale opacity-50"}`} />
      <span className="flex-1 min-w-0">
        <span className={`block truncate font-mono text-sm ${yes ? "" : "text-dim"}`} style={yes && color ? { color } : undefined}>{name}</span>
        <small className="block truncate text-xs text-dim">{note}</small>
      </span>
      {sw}
    </div>;
  return <div className="absolute inset-0 z-[1650]">
    <div onClick={onClose} className="absolute inset-0 bg-[#18100a55] animate-[fadein_.15s_ease-out]" />
    <div role="dialog" aria-label="New chat" className="absolute inset-x-0 bottom-0 max-h-[90%] max-w-[640px] mx-auto flex flex-col bg-paper rounded-t-[18px] shadow-[0_-6px_24px_#18100a33] animate-[rise_.22s_cubic-bezier(.2,.8,.2,1)]">
      <div className="flex-none px-4 pt-2">
        <div className="w-10 h-[5px] rounded-full bg-line mx-auto mb-2" />
        <div className="flex items-center">
          {only ? <b className="flex-1 flex items-center gap-2 font-mono text-[15px]"><img src={woltFace(only)} alt="" className="pixel w-8 h-8" /><span style={{ color: woltColor(only, ctx.wolts) }}>{only}</span></b>
            : <b className="flex-1 font-mono text-[13px] text-dim tracking-wide">NEW CHAT</b>}
          <button type="button" aria-label="Cancel" onClick={onClose} className="w-9 h-9 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={18} /></button>
        </div>
        {!only && <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={80} placeholder="Name it (optional)"
          className="w-full mt-1 rounded-lg border border-line bg-white px-3 py-1.5 font-mono font-semibold text-[13px] outline-none focus:border-acc" />}
        {/* the first message, looking like one: a bubble in your colour, and the send arrow the chat box has */}
        <div className="flex items-end gap-2 mt-3">
          <textarea autoFocus value={text} onChange={(e) => setText(e.target.value)} rows={3} placeholder={only ? `Message ${only}…` : "Message…"}
            className="flex-1 min-w-0 rounded-2xl rounded-br-sm border-2 px-3 py-2.5 text-[15px] leading-snug resize-none outline-none"
            style={{ background: mix(ctx.person(ctx.me).color, "#ffffff", 0.82), borderColor: mix(ctx.person(ctx.me).color, "#ffffff", 0.5) }} />
          <button type="button" aria-label="Send: starts the chat" onClick={start} disabled={!text.trim()}
            onPointerDown={(e) => e.preventDefault()} onMouseDown={(e) => e.preventDefault()}
            className="flex-none w-[46px] h-[46px] rounded-full bg-acc grid place-items-center border-0 cursor-pointer disabled:opacity-40 disabled:cursor-default"><SendHorizontal size={22} className="text-white" /></button>
        </div>
      </div>
      {!only && <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-4">
        <div className={sec}>Humans</div>
        {people.map((p) => { const me = p.email === ctx.me, yes = me || folks[p.email];
          return row(p.email, personAvatar(p.name, ctx.person(p.email).color, worn.people[p.email]), p.name + (me ? " (you)" : ""), ctx.person(p.email).color, yes,
            me ? "starts the chat" : yes ? "in this chat" : "not in this chat",
            <Switch on={yes} locked={me} label={`${yes ? "Leave out" : "Bring in"} ${p.name}`} flip={() => setFolks((s) => ({ ...s, [p.email]: !s[p.email] }))} />); })}
        <div className={sec}>Agents</div>
        {wolts.map((w) => { const yes = agentIn(w), byTag = tagged(w.wolt);
          return row(w.wolt, woltFace(w.wolt, w.creature), w.wolt, woltColor(w.wolt, ctx.wolts), yes,
            w.paused ? "paused in the room" : byTag ? "tagged in your message" : yes ? (w.wolt === main ? "default · in this chat" : "in this chat") : "not in this chat",
            <Switch on={yes} locked={!!w.paused || byTag || !may(w)} label={`${yes ? "Leave out" : "Bring in"} ${w.wolt}`} flip={() => setAgents((s) => ({ ...s, [w.wolt]: !s[w.wolt] }))} />); })}
      </div>}
      <div className="flex-none pb-[max(14px,env(safe-area-inset-bottom))]" />
    </div>
  </div>;
}

// A lodge phone's new message: every chat is you and one wolt, so no switches. "To:" completes a wolt's name as you
// type, the wolts are listed under it (working ones first), and tapping one (or Enter) puts it in "To:".
// Then you write, and Send starts the chat with that wolt. One chat per wolt: a wolt you already have a chat with
// opens that chat instead (onOpen), the WhatsApp way, so everything you say to a wolt lands in the same place.
export function ToSheet({ ctx, wolts, working, status, only, hasChat, onOpen, onStart, onClose }: {
  ctx: Ctx; wolts: Wolt[]; working: Record<string, unknown>; status?: Record<string, { now?: string } | undefined>; only?: string;
  hasChat?: (wolt: string) => boolean; onOpen?: (wolt: string) => void;
  onStart: (text: string, agents: Record<string, boolean>, people: Record<string, boolean>, title: string) => void; onClose: () => void;
}) {
  const [to, setTo] = useState(only || ""), [q, setQ] = useState(""), [text, setText] = useState(""), [hi, setHi] = useState(0);
  // a group: you + several wolts in one chat (the first one picked leads: it answers whatever names nobody)
  const [group, setGroup] = useState(false), [many, setMany] = useState<string[]>([]);
  const msg = useRef<HTMLTextAreaElement>(null), find = useRef<HTMLInputElement>(null);
  const v = q.trim().toLowerCase();
  const busy = (w: string) => !!working[w];
  const list = wolts.filter((w) => !w.paused && (!v || w.wolt.toLowerCase().includes(v)))
    .sort((a, b) => (v ? +b.wolt.toLowerCase().startsWith(v) - +a.wolt.toLowerCase().startsWith(v) : 0) || +busy(b.wolt) - +busy(a.wolt) || a.wolt.localeCompare(b.wolt));
  const pick = (w: string) => {
    if (group) { setMany((m) => m.includes(w) ? m.filter((x) => x !== w) : [...m, w]); setQ(""); setHi(0); return; }
    if (hasChat?.(w) && onOpen) { onOpen(w); return; } setTo(w); setQ(""); setHi(0); setTimeout(() => msg.current?.focus(), 0); };
  const unpick = () => { setTo(""); setTimeout(() => find.current?.focus(), 0); };
  const start = () => { const t = text.trim(); if (!t) return;
    if (group) { if (many.length >= 2) onStart(t, Object.fromEntries(many.map((w) => [w, true])), {}, ""); return; }
    if (to) onStart(t, { [to]: true }, {}, ""); };
  const ready = group ? many.length >= 2 : !!to;
  const mark = (n: string) => { const i = v ? n.toLowerCase().indexOf(v) : -1;
    return i < 0 ? n : <>{n.slice(0, i)}<b className="text-acc">{n.slice(i, i + v.length)}</b>{n.slice(i + v.length)}</>; };
  const row = (w: Wolt, i: number) => { const now = status?.[w.wolt]?.now;
    return <button key={w.wolt} type="button" onClick={() => pick(w.wolt)} onPointerDown={(e) => e.preventDefault()}
      className={`w-full flex items-center gap-2.5 px-4 py-2 border-0 border-t border-line text-left cursor-pointer ${v && i === hi ? "bg-[#f6efe4]" : "bg-transparent"}`}>
      <img src={woltFace(w.wolt, w.creature)} alt="" className="pixel w-[34px] h-[34px] flex-none" />
      <span className="flex-1 min-w-0">
        <span className="block truncate font-mono font-semibold text-sm" style={{ color: woltColor(w.wolt, ctx.wolts) }}>{mark(w.wolt)}</span>
        <small className="block truncate text-xs text-dim">{busy(w.wolt) ? "working" + (now ? " · " + now : "") : now || "resting"}{group || hasChat?.(w.wolt) ? "" : " · new chat"}</small>
      </span>
      {busy(w.wolt) && <i className="flex-none w-2 h-2 rounded-full bg-[#3aa45b]" />}
      {group && <span className={`flex-none w-6 h-6 rounded-full border-2 grid place-items-center text-[13px] ${many.includes(w.wolt) ? "border-acc bg-acc text-white" : "border-line"}`}>{many.includes(w.wolt) ? "✓" : ""}</span>}
    </button>; };
  const busyOnes = list.filter((w) => busy(w.wolt)), rest = list.filter((w) => !busy(w.wolt));
  const sec = "px-4 pt-3 pb-1 font-mono font-semibold text-[10.5px] tracking-[.08em] uppercase text-dim";
  const toWolt = wolts.find((w) => w.wolt === to);
  return <div className="absolute inset-0 z-[1650]">
    <div onClick={onClose} className="absolute inset-0 bg-[#18100a55] animate-[fadein_.15s_ease-out]" />
    <div role="dialog" aria-label="New message" className="absolute inset-x-0 bottom-0 h-[92%] max-w-[640px] mx-auto flex flex-col bg-paper rounded-t-[18px] shadow-[0_-6px_24px_#18100a33] animate-[rise_.22s_cubic-bezier(.2,.8,.2,1)]">
      <div className="flex-none px-4 pt-2">
        <div className="w-10 h-[5px] rounded-full bg-line mx-auto mb-1" />
        <div className="flex items-center">
          <b className="flex-1 font-mono text-[13px] text-dim tracking-wide">{group ? "NEW GROUP" : "NEW MESSAGE"}</b>
          {!only && <button type="button" onClick={() => { setGroup((g) => !g); setMany(to ? [to] : []); setTo(""); }}
            className={`h-8 px-3 mr-1 rounded-full border font-mono text-[12px] cursor-pointer ${group ? "border-acc bg-acc text-white" : "border-line bg-white text-dim"}`}>{group ? "Group ✓" : "＋ Group"}</button>}
          <button type="button" aria-label="Cancel" onClick={onClose} className="w-9 h-9 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={18} /></button>
        </div>
      </div>
      <label className="flex-none flex items-center gap-2 mx-4 mt-1 px-3 py-1.5 min-h-[44px] rounded-xl border border-line bg-white">
        <span className="text-dim text-sm">To:</span>
        {group && many.map((w, i) => { const x = wolts.find((y) => y.wolt === w);
          return <span key={w} className="inline-flex items-center gap-1 rounded-full bg-[#efe6f7] pl-0.5 pr-1 py-0.5">
            <img src={woltFace(w, x?.creature)} alt="" className="pixel w-6 h-6" />
            <b className="font-mono text-[13px]" style={{ color: woltColor(w, ctx.wolts) }}>{w}</b>{i === 0 && <small className="text-dim text-[10px]">leads</small>}
            <button type="button" aria-label={`Not ${w}`} onClick={() => pick(w)} className="w-6 h-6 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={13} /></button>
          </span>; })}
        {!group && toWolt ? <span className="inline-flex items-center gap-1.5 rounded-full bg-[#efe6f7] pl-0.5 pr-1 py-0.5">
            <img src={woltFace(toWolt.wolt, toWolt.creature)} alt="" className="pixel w-6 h-6" />
            <b className="font-mono text-[13px]" style={{ color: woltColor(toWolt.wolt, ctx.wolts) }}>{toWolt.wolt}</b>
            <button type="button" aria-label={`Not ${toWolt.wolt}`} onClick={unpick} className="w-6 h-6 grid place-items-center border-0 bg-transparent text-dim cursor-pointer"><X size={13} /></button>
          </span>
          : <input ref={find} autoFocus={!only} value={q} placeholder="type a wolt…" autoComplete="off" autoCapitalize="none" spellCheck={false}
              onChange={(e) => { setQ(e.target.value); setHi(0); }}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + list.length) % Math.max(1, list.length)); }
                if ((e.key === "Enter" || e.key === "Tab") && v && list[hi]) { e.preventDefault(); pick(list[hi].wolt); }
              }}
              className="flex-1 min-w-0 border-0 outline-none bg-transparent font-mono text-sm py-1" />}
      </label>
      {!group && to ? <div className="flex-1 min-h-0" onClick={() => msg.current?.focus()} />
        : <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain mt-1">
          {v ? list.map(row) : <>
            {busyOnes.length > 0 && <div className={sec}>Working now</div>}{busyOnes.map(row)}
            <div className={sec}>{busyOnes.length ? "Everyone else" : "Your wolts"}</div>{rest.map(row)}</>}
          {!list.length && <p className="px-4 py-6 text-center text-sm text-dim">No wolt called “{q.trim()}”</p>}
        </div>}
      <div className="flex-none flex items-end gap-2 px-4 pt-2 pb-[max(14px,env(safe-area-inset-bottom))] border-t border-line">
        <textarea ref={msg} autoFocus={!!only} value={text} onChange={(e) => setText(e.target.value)} rows={2}
          placeholder={group ? (many.length >= 2 ? `Message ${many.join(", ")}…` : "Pick 2 or more wolts, then write…") : to ? `Message ${to}…` : "Pick a wolt above, then write…"}
          className="flex-1 min-w-0 rounded-2xl border-2 px-3 py-2 text-[15px] leading-snug resize-none outline-none"
          style={{ background: mix(ctx.person(ctx.me).color, "#ffffff", 0.82), borderColor: mix(ctx.person(ctx.me).color, "#ffffff", 0.5) }} />
        <button type="button" aria-label="Send: starts the chat" onClick={start} disabled={!text.trim() || !ready}
          onPointerDown={(e) => e.preventDefault()} onMouseDown={(e) => e.preventDefault()}
          className="flex-none w-[46px] h-[46px] rounded-full bg-acc grid place-items-center border-0 cursor-pointer disabled:opacity-40 disabled:cursor-default"><SendHorizontal size={22} className="text-white" /></button>
      </div>
    </div>
  </div>;
}
