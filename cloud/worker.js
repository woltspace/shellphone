import {createStreamsHandler, StreamObject as Upstream} from "@durable-streams/server-cloudflare";
// Test-only instrumentation. No message data or identifying paths logged.
export class StreamObject extends Upstream {
  constructor(ctx, env) {
    super(ctx,env);
    console.log("stream constructed");
  }
  async eraseRoomStream() {
    // Private binding RPC. This deployment does not permit forks.
    await this.ctx.storage.deleteAll();
    if (this.ctx.storage.sql.exec("SELECT count(*) AS n FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name NOT LIKE '_cf_%'").one().n) throw Error("stream cleanup incomplete");
    return true;
  }
  async alarm() { console.log("stream alarm"); return super.alarm(); }
}
import { DurableObject } from "cloudflare:workers";
import page from "./join.html";

const IDLE=604800, MAX_AGE=2592000, RENEW_EVERY=3600;
const json = Response.json.bind(Response);
const fail = status => json({error:status},{status});
const secret = () => crypto.randomUUID()+crypto.randomUUID();
async function digest(value) {
  const bytes = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,"0")).join("");
}
export default {
  async fetch(req,env) {
    const url = new URL(req.url);
    if (url.protocol!=="https:") return fail(403);
    const origin=req.headers.get("Origin");
    if (origin && origin!==url.origin) return fail(403);
    if (url.pathname==="/rooms" && req.method==="POST") {
      const setup=env.SETUP_SECRET;
      if (!setup || !/^[a-f0-9]{64}$/.test(setup)) return fail(503);
      const expected=new TextEncoder().encode("Bearer "+setup);
      const actual=new TextEncoder().encode(req.headers.get("Authorization")||"");
      if (actual.length!==expected.length || !crypto.subtle.timingSafeEqual(actual,expected)) return fail(403);
      const room=env.ROOMS.newUniqueId();
      const owner=await env.ROOMS.get(room).createRoom();
      return json({base:new URL("/r/"+room+"/",url).href,...owner},{headers:{"Cache-Control":"no-store"}});
    }
    const match=url.pathname.match(/^\/r\/([a-f0-9]{64})\/[a-z]*$/);
    if (!match) return fail(404);
    let room;
    try {room=env.ROOMS.idFromString(match[1]);} catch {return fail(404);}
    if (!["GET","POST"].includes(req.method)) return fail(403);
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
    const action=url.pathname.split("/").pop();
    const res=await env.ROOMS.get(room).fetch(req);
    if(["join","invite","revoke","delete","rotate"].includes(action))
      console.log(JSON.stringify({action,status:res.status}));
    return res;
  }
};

export class Room extends DurableObject {
  constructor(ctx,env) {
    super(ctx,env);
    console.log("room constructed",ctx.getWebSockets().length);
    this.active=new Set();
    this.boot = crypto.randomUUID();
    this.q = (sql,...args)=>ctx.storage.sql.exec(sql,...args).toArray();
  }
  async createRoom() {
    const key=secret(), hash=await digest(key), id=crypto.randomUUID();
    this.q(`CREATE TABLE IF NOT EXISTS members(id TEXT PRIMARY KEY, role TEXT, hash TEXT UNIQUE, expires INTEGER, deadline INTEGER);
      CREATE TABLE IF NOT EXISTS invites(id TEXT PRIMARY KEY, role TEXT, hash TEXT UNIQUE, expires INTEGER);
      CREATE TABLE IF NOT EXISTS grants(agent TEXT, thread TEXT, PRIMARY KEY(agent,thread));
      CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, thread TEXT);
      CREATE TABLE IF NOT EXISTS channels(thread TEXT PRIMARY KEY); CREATE TABLE IF NOT EXISTS guests(id TEXT PRIMARY KEY, device TEXT UNIQUE, joined INTEGER, seen INTEGER, blocked INTEGER);
      CREATE TABLE IF NOT EXISTS lifecycle(deleting INTEGER);`);
    this.q("INSERT INTO lifecycle VALUES(0)");
    this.q("INSERT INTO members VALUES(?,?,?,NULL,NULL)",id,"owner",hash);
    return {id,key};
  }
  async destroyRoom() {
    if(this.deleting) return fail(409);
    this.deleting=true;
    try { return await this.drainRoom(); }
    finally { this.deleting=false; }
  }
  async drainRoom() {
    this.q("UPDATE lifecycle SET deleting=1");
    for(const ws of this.ctx.getWebSockets()) {
      try {ws.send('{"revoked":true}'); ws.close(4003,"deleted");} catch {}
    }
    // Let earlier operations finish their own I/O before clearing durable storage.
    await Promise.allSettled([...this.active]);
    const prefix=this.ctx.id.toString()+"/";
    // The deleting marker survives interruptions. The owner can retry.
    for (const {thread} of this.q("SELECT thread FROM channels")) {
      const stream=this.env.STREAMS.getByName("/events/"+prefix+thread);
      await stream.eraseRoomStream();
    }
    while(true) {
      const batch=await this.env.FILES.list({prefix,limit:100});
      if (!batch.objects.length) break;
      await this.env.FILES.delete(batch.objects.map(o=>o.key));
    }
    await this.ctx.storage.deleteAll();
    return json({deleted:true});

  }
  webSocketMessage(ws) { ws.close(1008,"receive only"); }
  webSocketClose(ws) { ws.close(1000,"closed"); }
  webSocketError(ws) { ws.close(1011,"error"); }
  ring(agent,thread) {
    for (const ws of this.ctx.getWebSockets(agent)) {
      try { ws.send(JSON.stringify({thread})); } catch { /* reconnect resumes from cursor */ }
    }
  }
  async fetch(req) {
    if (req.method==="POST" && new URL(req.url).pathname.endsWith("/delete"))
      return this.handle(req,{});
    const pending=this.dispatch(req);
    this.active.add(pending);
    try {return await pending;} finally {this.active.delete(pending);}
  }
  async dispatch(req) {
      const session={};
      const res=await this.handle(req,session);
      if(!res.ok || !session.renew) return res;
      const cookie=session.renew();
      if(!cookie) return res;
      const headers=new Headers(res.headers);
      headers.set("Set-Cookie",cookie);
      headers.set("Cache-Control","no-store");
      return new Response(res.body,{status:res.status,headers});
  }
  async handle(req,renewal) {

    const url = new URL(req.url);
    const op = req.method+" "+url.pathname.split("/").pop();

    const path="/r/"+this.ctx.id.toString()+"/";
    const cookieName="__Secure-sp";
    const cookie=(req.headers.get("Cookie")||"").split(/;\s*/).find(x=>x.startsWith(cookieName+"="))?.slice(cookieName.length+1);
    const session=(key,age)=>cookieName+"="+key+"; Path="+path+"; Max-Age="+age+"; HttpOnly; Secure; SameSite=Strict";
    if (!this.q("SELECT 1 FROM sqlite_schema WHERE name='lifecycle'").length)
      return json({error:404},{status:404,headers:cookie?{"Set-Cookie":session("",0)}:{}});
    if (this.q("SELECT deleting FROM lifecycle")[0]?.deleting && op!=="POST delete") return fail(410);
    if(op==="GET " && this.env.UI)
      return this.env.UI.fetch(new Request(new URL("/",url)));
    if (op==="GET ") return new Response(page,{headers:{"Content-Type":"text/html;charset=utf-8","Cache-Control":"no-store","Referrer-Policy":"no-referrer"}});
    const bearer = req.headers.get("Authorization")?.match(/^Bearer (.+)$/)?.[1];
    if (!bearer && (!cookie || op==="POST join")) return fail(401);
    if (!bearer && req.method==="POST" && req.headers.get("Origin")!==url.origin) return fail(403);
    const hash = await digest(bearer||cookie);
    const q = this.q;
    if(op==="POST join" || op==="POST invite"){
      const window=Math.floor(Date.now()/60000);
      q("CREATE TABLE IF NOT EXISTS limits(action TEXT PRIMARY KEY,minute INTEGER,n INTEGER)");
      const [rate]=q("INSERT INTO limits VALUES(?,?,1) ON CONFLICT(action) DO UPDATE SET n=CASE WHEN minute=? THEN n+1 ELSE 1 END, minute=excluded.minute RETURNING n",op,window,window);
      if(rate.n>30)return fail(429);
    }
    const disconnect = target=>{
      q("DELETE FROM members WHERE id=? AND role='person'",target);
      for(const socket of this.ctx.getWebSockets(target)){
        try{socket.send(JSON.stringify({revoked:true}));socket.close(4003,"removed")}catch{}
      }
    };
    const issue = (role,key,keyHash,device=null)=>{
      q("CREATE TABLE IF NOT EXISTS guests(id TEXT PRIMARY KEY, device TEXT UNIQUE, joined INTEGER, seen INTEGER, blocked INTEGER)");
      const prior=device && q("SELECT id FROM guests WHERE device=?",device)[0];
      const id = prior?.id || crypto.randomUUID();
      const person=["person","host"].includes(role), age=IDLE;
      if(device){
        if(prior) disconnect(id);
        q("INSERT INTO guests VALUES(?,?,?,?,0) ON CONFLICT(id) DO UPDATE SET seen=excluded.seen",id,device,Date.now(),Date.now());
      }
      q("INSERT INTO members VALUES(?,?,?,?,?)",id,role,keyHash,person?Date.now()+age*1000:null,role==="host"?Date.now()+MAX_AGE*1000:null);
      const headers={"Cache-Control":"no-store"};
      if (person) headers["Set-Cookie"]=session(key,age);
      return json(person?{id,role}:{id,role,key},{headers});
    };
    if (op==="POST join") {
      const expected = req.headers.get("X-Join-Role");
      if (op==="POST join" && !["agent","person","host"].includes(expected)) return fail(400);
      const marker=req.headers.get("Cookie")?.match(/(?:^|;\s*)__Secure-guest=([a-f0-9-]{72})(?:;|$)/)?.[1];
      const device=marker && expected==="person"?await digest(marker):null;
      const fresh=secret(), freshHash=await digest(fresh);
      const key = secret(), keyHash = await digest(key);
      if (this.deleting) return fail(410);
      return this.ctx.storage.transactionSync(()=>{

        q("CREATE TABLE IF NOT EXISTS guests(id TEXT PRIMARY KEY, device TEXT UNIQUE, joined INTEGER, seen INTEGER, blocked INTEGER)");
        const known=device && q("SELECT blocked FROM guests WHERE device=?",device)[0];
        if(known?.blocked)return fail(403);
        const [invite] = q("DELETE FROM invites WHERE hash=? AND role=? AND expires>? RETURNING role",hash,expected,Date.now());
        if(!invite)return fail(403);
        if(expected!=="person")return issue(invite.role,key,keyHash);
        const res=issue("person",key,keyHash,known?device:freshHash);
        res.headers.append("Set-Cookie","__Secure-guest="+(known?marker:fresh)+"; Path="+path+"; Max-Age=31536000; HttpOnly; Secure; SameSite=Strict");
        return res;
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
    if (this.deleting) return fail(410);
    if (op==="POST delete" && !q("SELECT 1 FROM sqlite_schema WHERE name='lifecycle'").length) return fail(404);
    const [member] = q("SELECT id,role,expires,deadline FROM members WHERE hash=? AND (expires IS NULL OR expires>?)",hash,Date.now());
    if (!member || (["person","host"].includes(member.role))!==!bearer)
      return bearer?fail(401):json({error:401},{status:401,headers:{"Set-Cookie":session("",0)}});
    if (["person","host"].includes(member.role)) renewal.renew=()=>{
      const now=Date.now();
      const next=member.role==="person"?now+IDLE*1000:Math.min(now+IDLE*1000,member.deadline);
      if(next<=member.expires || this.deleting) return null;
      if(!q("UPDATE members SET expires=? WHERE id=? AND expires>? AND expires<=? RETURNING id",
            next,member.id,now,now+(IDLE-RENEW_EVERY)*1000).length) return null;
      return session(cookie,Math.ceil((next-now)/1000));
    };
    if (op==="POST delete") return member.role==="owner"?this.destroyRoom():fail(403);
    const {id,role} = member;
    if(role==="person")q("UPDATE guests SET seen=? WHERE id=? AND seen<?",Date.now(),id,Date.now()-60000);
    if (op==="POST people") {
      if(role!=="owner" && role!=="host")return fail(403);
      const target=data.id,action=data.action;
      if(action!=="list"){
        const [guest]=typeof target==="string"?q("SELECT id FROM guests WHERE id=?",target):[];
        if(!guest || !["remove","block","unblock"].includes(action))return fail(400);
        if(action!=="unblock") disconnect(target);
        if(action!=="remove")q("UPDATE guests SET blocked=? WHERE id=?",action==="block"?1:0,target);
      }
      return json({guests:q("SELECT g.id,g.joined,g.seen,g.blocked FROM guests g LEFT JOIN members m ON m.id=g.id WHERE g.blocked=1 OR (m.role='person' AND m.expires>?) ORDER BY g.seen DESC",Date.now())},{headers:{"Cache-Control":"no-store"}});
    }
    if (op==="GET bell") {
      if (role==="owner") return fail(403);
      if (req.headers.get("Upgrade")?.toLowerCase()!=="websocket") return fail(426);
      const open=this.ctx.getWebSockets(id).filter(ws=>ws.readyState===1);
      if(open.length>=2) open.sort((a,b)=>(a.deserializeAttachment()||0)-(b.deserializeAttachment()||0))[0].close(4008,"replaced");
      const [client,server]=Object.values(new WebSocketPair());
      this.ctx.acceptWebSocket(server,[id]);server.serializeAttachment(Date.now());
      return new Response(null,{status:101,webSocket:client});
    }
    if(op==="POST rotate" && role==="agent"){
      const key=secret(), next=await digest(key);
      if(this.deleting || !q("UPDATE members SET hash=? WHERE id=? AND hash=? RETURNING id",next,id,hash).length)return fail(401);
      for(const ws of this.ctx.getWebSockets(id)) ws.close(4009,"rotated");
      return json({id,key},{headers:{"Cache-Control":"no-store"}});
    }
    if (op==="GET me") return json({id,role,boot:this.boot});
    if (op==="POST invite" && (role==="owner" || (role==="host" && data.role==="person"))) {
      const ttl = data.ttl ?? 900;
      if (!["person","agent","host"].includes(data.role) || !Number.isInteger(ttl) || ttl<1 || ttl>3600) return fail(400);
      const invite = crypto.randomUUID();
      q("INSERT INTO invites VALUES(?,?,?,?)",invite,data.role,inviteHash,Date.now()+ttl*1000);
      return json({id:invite,link:new URL(".",url).href+"#"+(data.role==="host"?"host.":"")+token});
    }
    if (op==="POST revoke" && role==="owner" && typeof data.id==="string") {
      q("DELETE FROM invites WHERE id=?",data.id);
      q("DELETE FROM grants WHERE agent=?",data.id);
      q("DELETE FROM members WHERE id=? AND role!='owner'",data.id);
      for(const socket of this.ctx.getWebSockets(data.id)) {
        try { socket.send(JSON.stringify({revoked:true})); } catch { /* already gone */ }
        try { socket.close(4003,"revoked"); } catch { console.log("close failed"); }
      }
      return json({ok:true});
    }
    const params = url.searchParams;
    const thread = data.thread ?? params.get("thread") ?? "main";
    if (typeof thread!=="string" || !/^[a-z0-9-]{1,48}$/.test(thread)) return fail(400);
    if (op==="POST grant" && role==="owner" && thread!=="main" && typeof data.agent==="string") {
      if (!q("SELECT 1 FROM members WHERE role='agent' AND id=?",data.agent).length) return fail(404);
      if(!q("SELECT 1 FROM channels WHERE thread=?",thread).length) return fail(404);
      q("INSERT OR IGNORE INTO grants VALUES(?,?)",data.agent,thread);
      this.ring(data.agent,thread);
      return json({ok:true});
    }
    const allowed = t => role!=="agent" || (t!=="main" &&
      q("SELECT 1 FROM grants WHERE agent=? AND thread=?",id,t).length>0);
    const auth=(t=thread)=>{
      if(this.deleting) return fail(410);
      if(!q("SELECT 1 FROM members WHERE id=? AND hash=? AND (expires IS NULL OR expires>?)",id,hash,Date.now()).length) return fail(401);
      if(!allowed(t)) return fail(403);
    };
    if (op==="GET threads")
      return json(q("SELECT thread FROM grants WHERE agent=? ORDER BY thread",id));
    if (op==="GET download") {
      const file = params.get("id");
      const [meta] = q("SELECT thread FROM files WHERE id=?",file);
      if (!meta || !allowed(meta.thread)) return fail(403);
      const obj = await this.env.FILES.get(this.ctx.id.toString()+"/"+file);
      const denied=auth(meta.thread);
      if(denied){await obj?.body.cancel();return denied;}
      return obj ? new Response(obj.body,{headers:{"Content-Type":"application/octet-stream","Content-Disposition":"attachment","Cache-Control":"no-store"}}) : fail(404);
    }
    if (!allowed(thread)) return fail(403);
    if (op==="POST upload") {
      const file = crypto.randomUUID();
      const objectKey=this.ctx.id.toString()+"/"+file;
      let committed=false;
      try {
        await this.env.FILES.put(objectKey,bytes);
        const denied=auth();
        if(denied) return denied;
        q("INSERT INTO files VALUES(?,?)",file,thread);
        committed=true;
        return json({file});
      } finally {
        if(!committed) await this.env.FILES.delete(objectKey);
      }
    }
    const create = op==="POST provision" && role==="owner";
    const append = op==="POST stream";
    const read = op==="GET stream";
    if (!create && !append && !read) return fail(403);
    if (!create && !q("SELECT 1 FROM channels WHERE thread=?",thread).length) return fail(404);
    const target = new URL("/events/"+this.ctx.id.toString()+"/"+thread,url);
    const init = {method:create?"PUT":req.method, headers:{}};
    if (create) q("INSERT OR IGNORE INTO channels VALUES(?)",thread);
    if (create || append) init.headers["Content-Type"]="application/json";
    if (append) {
      if (typeof data.body!=="string" || data.body.length>4096) return fail(400);
      const cid=typeof data.cid==="string" && /^[a-z0-9-]{1,64}$/.test(data.cid)?data.cid:crypto.randomUUID();
      const reply=typeof data.reply==="string" && /^[a-z0-9-]{1,110}$/.test(data.reply)?data.reply:undefined;
      const files=[];
      if(Array.isArray(data.files)){
        if(data.files.length>10)return fail(400);
        for(const f of data.files){
          if(!f || typeof f.id!=="string" || typeof f.name!=="string" || !q("SELECT 1 FROM files WHERE id=? AND thread=?",f.id,thread).length)return fail(400);
          files.push({id:f.id,name:f.name.slice(0,180),size:Number(f.size)||0});
        }
      }
      init.body=JSON.stringify({sender:id,role,thread,body:data.body,cid,reply,files,at:Date.now()/1000});
      // Scope one ordered producer per credential and stream.
      const seq=req.headers.get("Producer-Seq");
      if (seq!==null) {
        init.headers["Producer-Id"]=id;
        init.headers["Producer-Epoch"]="0";
        init.headers["Producer-Seq"]=seq;
      }
    }
    if (read) {
      if (params.has("live")) return fail(400);
      for(const field of ["offset"])
        if(params.has(field)) target.searchParams.set(field,params.get(field));
    }
    // Only the reconstructed request reaches the protocol implementation.
    const handler=createStreamsHandler({cors:false,auth:()=>auth()});
    const result=await handler(new Request(target,init),this.env);
    if(!this.deleting && append && result.ok){
      for(const p of q("SELECT id FROM members WHERE role IN ('person','host') AND expires>?",Date.now())) this.ring(p.id,thread);
    }
    if (!this.deleting && append && result.ok && thread!=="main") {
      for (const {agent} of q("SELECT agent FROM grants WHERE thread=?",thread))
        this.ring(agent,thread);
    }

    if (read) {
      const denied=auth();
      if(denied){ await result.body?.cancel(); return denied; }
    }
    return result;
  }
}
