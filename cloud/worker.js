import { DurableObject } from "cloudflare:workers";
import page from "./join.html";

const json = Response.json.bind(Response);
const fail = status => json({error:status},{status});
const secret = () => crypto.randomUUID()+crypto.randomUUID();
async function digest(value) {
  const bytes = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,"0")).join("");
}
export default {
  async fetch(req,env) {
    const match = new URL(req.url).pathname.match(/^\/r\/([a-z0-9-]{1,48})\/[a-z]*$/);
    if (!match) return fail(404);
    // Finish reading bounded bodies before forwarding to avoid a response
    // racing the incoming stream on early exits such as invite redemption.
    if (req.body) {
      const length = Number(req.headers.get("Content-Length"));
      const max = match[0].endsWith("/upload") ? 1024*1024 : 32768;
      if (!length || length>max) return fail(413);
      const body = await req.arrayBuffer();
      if (body.byteLength!==length) return fail(400);
      req = new Request(req.url,{method:req.method,headers:req.headers,body});
    }
    return env.ROOMS.getByName(match[1]).fetch(req);
  }
};

export class Room extends DurableObject {
  constructor(ctx,env) {
    super(ctx,env);
    this.boot = crypto.randomUUID();
    this.q = (sql,...args)=>ctx.storage.sql.exec(sql,...args).toArray();
    this.q(`CREATE TABLE IF NOT EXISTS members(id TEXT PRIMARY KEY, role TEXT, hash TEXT UNIQUE);
      CREATE TABLE IF NOT EXISTS invites(id TEXT PRIMARY KEY, role TEXT, hash TEXT UNIQUE, expires INTEGER);
      CREATE TABLE IF NOT EXISTS grants(agent TEXT, thread TEXT, PRIMARY KEY(agent,thread));
      CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, thread TEXT);
      CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, thread TEXT, body TEXT);`);
  }
  async fetch(req) {
    const url = new URL(req.url);
    const op = req.method+" "+url.pathname.split("/").pop();
    if (op==="GET ") return new Response(page,{headers:{"Content-Type":"text/html;charset=utf-8","Cache-Control":"no-store","Referrer-Policy":"no-referrer"}});
    const auth = req.headers.get("Authorization")?.match(/^Bearer (.+)$/)?.[1];
    if (!auth) return fail(401);
    const hash = await digest(auth);
    const q = this.q;
    const issue = (role,key,keyHash)=>{
      const id = crypto.randomUUID();
      q("INSERT INTO members VALUES(?,?,?)",id,role,keyHash);
      return json({id,role,key});
    };
    if (op==="POST init" || op==="POST join") {
      const expected = req.headers.get("X-Join-Role");
      if (op==="POST join" && !["agent","person"].includes(expected)) return fail(400);
      const key = secret(), keyHash = await digest(key);
      return this.ctx.storage.transactionSync(()=>{
        if (op==="POST init") {
          if (auth!==this.env.BOOTSTRAP || q("SELECT 1 FROM members LIMIT 1").length) return fail(403);
          return issue("owner",key,keyHash);
        }
        const [invite] = q("DELETE FROM invites WHERE hash=? AND role=? AND expires>? RETURNING role",hash,expected,Date.now());
        return invite ? issue(invite.role,key,keyHash) : fail(403);
      });
    }
    let data = {};
    if (req.method==="POST" && op!=="POST upload") {
      try { data = await req.json(); } catch { return fail(400); }
      if (!data || typeof data!=="object") return fail(400);
    }
    const maxBytes = 1024*1024;
    let bytes;
    if (op==="POST upload") {
      const length = Number(req.headers.get("Content-Length"));
      if (!length || length>maxBytes) return fail(413);
      bytes = await req.arrayBuffer();
      if (bytes.byteLength!==length) return fail(400);
    }
    const token = op==="POST invite" ? secret() : "";
    const inviteHash = token && await digest(token);
    const [member] = q("SELECT id,role FROM members WHERE hash=?",hash);
    if (!member) return fail(401);
    const {id,role} = member;
    if (op==="GET me") return json({id,role,boot:this.boot});
    if (op==="POST invite" && role==="owner") {
      const ttl = data.ttl ?? 900;
      if (!["person","agent"].includes(data.role) || !Number.isInteger(ttl) || ttl<1 || ttl>3600) return fail(400);
      const invite = crypto.randomUUID();
      q("INSERT INTO invites VALUES(?,?,?,?)",invite,data.role,inviteHash,Date.now()+ttl*1000);
      return json({id:invite,link:new URL(".",url).href+"#"+token});
    }
    if (op==="POST revoke" && role==="owner" && typeof data.id==="string") {
      q("DELETE FROM invites WHERE id=?",data.id);
      q("DELETE FROM members WHERE id=? AND role!='owner'",data.id);
      return json({ok:true});
    }
    const params = url.searchParams;
    const thread = data.thread ?? params.get("thread") ?? "main";
    if (typeof thread!=="string" || !/^[a-z0-9-]{1,48}$/.test(thread)) return fail(400);
    if (op==="POST grant" && role==="owner" && thread!=="main" && typeof data.agent==="string") {
      if (!q("SELECT 1 FROM members WHERE role='agent' AND id=?",data.agent).length) return fail(404);
      q("INSERT OR IGNORE INTO grants VALUES(?,?)",data.agent,thread);
      return json({ok:true});
    }
    const allowed = t => role!=="agent" || (t!=="main" &&
      q("SELECT 1 FROM grants WHERE agent=? AND thread=?",id,t).length>0);
    if (op==="GET threads")
      return json(q("SELECT thread FROM grants WHERE agent=? ORDER BY thread",id));
    if (op==="GET download") {
      const file = params.get("id");
      const [meta] = q("SELECT thread FROM files WHERE id=?",file);
      if (!meta || !allowed(meta.thread)) return fail(403);
      const obj = await this.env.FILES.get(file);
      return obj ? new Response(obj.body,{headers:{"Content-Type":"application/octet-stream","Content-Disposition":"attachment","Cache-Control":"no-store"}}) : fail(404);
    }
    if (!allowed(thread)) return fail(403);
    if (op==="POST upload") {
      const file = crypto.randomUUID();
      await this.env.FILES.put(file,bytes);
      q("INSERT INTO files VALUES(?,?)",file,thread);
      return json({file});
    }
    if (op==="POST send" && typeof data.body==="string" && data.body.length<=4096)
      return json(q("INSERT INTO messages(sender,thread,body) VALUES(?,?,?) RETURNING id",id,thread,data.body)[0]);
    if (op==="GET messages") {
      const after = Number(params.get("after") ?? 0);
      const limit = Number(params.get("limit") ?? 50);
      if (!Number.isSafeInteger(after) || after<0 || !Number.isInteger(limit) || limit<1 || limit>100) return fail(400);
      return json(q("SELECT * FROM messages WHERE thread=? AND id>? ORDER BY id LIMIT ?",thread,after,limit));
    }
    return fail(403);
  }
}
