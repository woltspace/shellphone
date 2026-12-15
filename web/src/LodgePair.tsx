import { useEffect, useState } from "react";

type Connection = { connected: boolean; room?: string; since?: number };

export function LodgePair() {
  const [value, setValue] = useState("");
  const [state, setState] = useState<Connection>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function request(op: "status" | "approve" | "disconnect") {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/lodges", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify(op === "approve" ? {op, code: value} : {op}),
      });
      if (!r.ok) {
        setError(r.status===429 ? "Too many attempts. Wait three minutes." : r.status===400 ? "Check the code or request a fresh one." : "Couldn’t update this connection.");
        return;
      }
      setState(await r.json());
      setValue("");
    } catch { setError("Room unavailable. Try again."); }
    finally { setBusy(false); }
  }
  useEffect(() => { void request("status"); }, []);
  if (!state) return null;
  return <details className="px-4 py-3 text-ink">
    <summary className="cursor-pointer font-semibold">Connected Lodges</summary>
    {state.connected ? <div className="mt-3">
      <strong>One Lodge connected to {state.room}</strong>
      <p className="my-2 text-sm">Chat, files and activity alerts since {new Date((state.since || 0)*1000).toLocaleString()}.</p>
      <button type="button" disabled={busy} className="rounded-xl bg-panel p-3 text-acc" onClick={()=>{if(confirm("Disconnect this Lodge and stop its alerts?"))void request("disconnect")}}>Disconnect Lodge</button>
    </div> : <form className="mt-3" onSubmit={event=>{event.preventDefault(); void request("approve")}}>
      <p className="text-sm">Only enter a code you requested in your own Lodge. It can read this room, post as you, send and download files, and check activity. It cannot manage the room.</p>
      <input aria-label="Lodge code" placeholder="XXXXX-XXXXX" required maxLength={11} autoCapitalize="characters" autoComplete="off" spellCheck={false} className="my-3 w-full rounded-xl bg-panel p-3 font-mono text-base uppercase" value={value} onChange={e=>setValue(e.target.value)}/>
      <button type="submit" disabled={busy||value.replace("-","").trim().length!==10} className="rounded-xl bg-acc p-3 text-white">Approve Lodge</button>
    </form>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
