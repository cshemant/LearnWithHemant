const BASE="https://learnwithhemant.com",PAGE=BASE+"/research/conferences/tools/";
const result=(x,status=200)=>new Response(JSON.stringify(x),{status,headers:{"Content-Type":"application/json;charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","X-Robots-Tag":"noindex"}});
const now=()=>new Date().toISOString();
const today=()=>new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const enc=new TextEncoder(),hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("");
const sha=async x=>hex(await crypto.subtle.digest("SHA-256",enc.encode(x)));
const secretOK=s=>typeof s==="string"&&s.length>=32;
function same(a,b){if(a.length!==b.length)return false;let n=0;for(let i=0;i<a.length;i++)n|=a.charCodeAt(i)^b.charCodeAt(i);return n===0}
async function sign(env,action,id){const key=await crypto.subtle.importKey("raw",enc.encode(env.CONFERENCE_ALERT_SIGNING_KEY),{name:"HMAC",hash:"SHA-256"},false,["sign"]);return id+"."+hex(await crypto.subtle.sign("HMAC",key,enc.encode(action+":"+id)))}
async function tokenID(env,action,t){if(typeof t!=="string"||!/^[a-f0-9-]{36}\.[a-f0-9]{64}$/.test(t))return "";return same(t,await sign(env,action,t.split(".")[0]))?t.split(".")[0]:""}
async function send(env,to,subject,text,key,unsubscribe){const headers={"Authorization":"Bearer "+env.RESEND_API_KEY,"Content-Type":"application/json","Idempotency-Key":key};let payload={from:env.CONFERENCE_ALERT_FROM,to:[to],subject,text};if(unsubscribe)payload.headers={"List-Unsubscribe":"<"+unsubscribe+">"};const r=await fetch("https://api.resend.com/emails",{method:"POST",headers,body:JSON.stringify(payload),signal:AbortSignal.timeout(15000),redirect:"error"});if(!r.ok)throw Error("Mail delivery failed");}
async function body(req){if(!(req.headers.get("content-type")||"").includes("application/json"))throw Error();let n=0,parts=[],reader=req.body?.getReader();if(!reader)throw Error();for(;;){let {value,done}=await reader.read();if(done)break;n+=value.length;if(n>4096){await reader.cancel();throw Error()}parts.push(value)}let b=new Uint8Array(n),i=0;for(const p of parts){b.set(p,i);i+=p.length}return JSON.parse(new TextDecoder().decode(b))}
const clean=(v,max)=>typeof v==="string"&&v.length<=max?v.trim().replace(/\s+/g," "):"";
const ready=env=>env.CONFERENCE_ALERTS_DB&&secretOK(env.CONFERENCE_ALERT_SIGNING_KEY)&&env.RESEND_API_KEY&&env.CONFERENCE_ALERT_FROM;
function matches(r,s,day){return r&&/^[a-z0-9-]+-[a-f0-9]{12}$/.test(r.id)&&r.date>=day&&["open","today"].includes(r.status)&&r.deadline>=day&&r.checked&&Date.parse(day)-Date.parse(r.checked)<=7*86400000&&Date.parse(day)>=Date.parse(r.checked)&&(!s.city||String(r.location).toLowerCase().includes(s.city.toLowerCase()))&&s.topics.toLowerCase().split(",").map(x=>x.trim()).filter(Boolean).some(x=>[r.name,r.host,(r.topics||[]).join(" ")].join(" ").toLowerCase().includes(x))}
async function digest(env,db){
 const day=today(),stamp=now(),url=BASE+"/research/conferences/research-tools.json?day="+day;
 const res=await fetch(url,{cache:"no-store",redirect:"error",signal:AbortSignal.timeout(15000)});if(!res.ok)throw Error("Feed unavailable");
 const raw=await res.text();if(raw.length>10000000)throw Error("Feed too large");const feed=JSON.parse(raw);
 if(feed.as_of!==day||!Array.isArray(feed.items))return result({message:"Today's published snapshot is not ready; retry after deployment."},409);
 const limit=Math.min(20,Math.max(1,Math.floor(Number(env.CONFERENCE_ALERT_BATCH)||20)));
 const r=await db.prepare("SELECT * FROM conference_alert_subscribers WHERE confirmed=1 AND (last_attempt='' OR last_attempt<?) ORDER BY last_attempt,created_at LIMIT ?").bind(new Date(Date.parse(day+"T00:00:00+05:30")).toISOString(),limit).all();
 let sent=0,failed=0;
 for(const s of r.results||[]){
  try{
   let last;try{last=JSON.parse(s.last_seen)}catch{last={}}
   const fresh=feed.items.filter(x=>matches(x,s,day)).sort((a,b)=>a.deadline.localeCompare(b.deadline));
   const keep={},changes=[];for(const x of fresh){const fp=await sha(x.id+"|"+x.deadline);if(last[x.id]===fp)keep[x.id]=fp;else if(changes.length<12){changes.push(x);keep[x.id]=fp}}
   if(changes.length){
    const sub=await db.prepare("SELECT confirmed FROM conference_alert_subscribers WHERE id=?").bind(s.id).first();if(!sub?.confirmed)continue;
    const unsubscribe=PAGE+"#unsubscribe="+await sign(env,"unsubscribe",s.id);
    const text="New or changed open submission deadlines matching your interests:\n\n"+changes.map(x=>x.name+"\n"+x.location+" | Deadline: "+x.deadline+"\n"+BASE+"/research/conferences/event/"+x.id+"/").join("\n\n")+"\n\nConfirm all information with the official organizer.\nUnsubscribe: "+unsubscribe;
    await send(env,s.email,"Research conference alerts — "+day,text,"digest-"+s.id+"-"+day,unsubscribe);sent++;
   }
   await db.prepare("UPDATE conference_alert_subscribers SET last_seen=?,last_attempt=? WHERE id=? AND confirmed=1").bind(JSON.stringify(keep),stamp,s.id).run();
  }catch{failed++;/* No credential or email logging. Retry next invocation. */}
 }
 return result({examined:r.results?.length||0,sent,failed},failed?502:200);
}
export async function onRequest({request,env}){
 if(!ready(env))return result({error:"Email alerts are not configured yet."},503);
 if(request.method!=="POST")return result({error:"Method not allowed"},405);
 const origin=request.headers.get("Origin");if(origin&&origin!==new URL(request.url).origin)return result({error:"Origin not allowed"},403);
 let x;try{x=await body(request)}catch{return result({error:"Invalid request"},400)}
 if(!x||typeof x!=="object")return result({error:"Invalid request"},400);
 const db=env.CONFERENCE_ALERTS_DB;
 try{
 if(x.action==="digest"){
  const a=request.headers.get("Authorization")||"";if(!secretOK(env.CONFERENCE_ALERT_JOB_TOKEN)||!same(await sha(a),await sha("Bearer "+env.CONFERENCE_ALERT_JOB_TOKEN)))return result({error:"Unauthorized"},401);
  return await digest(env,db);
 }
 if(x.action==="confirm"||x.action==="unsubscribe"){
  const id=await tokenID(env,x.action,x.token);if(!id)return result({error:"Invalid link."},400);
  if(x.action==="unsubscribe"){await db.prepare("DELETE FROM conference_alert_subscribers WHERE id=?").bind(id).run();return result({message:"Unsubscribed. Your email has been removed."})}
  const r=await db.prepare("UPDATE conference_alert_subscribers SET confirmed=1 WHERE id=? AND created_at>=?").bind(id,new Date(Date.now()-48*3600000).toISOString()).run();
  return r.meta?.changes?result({message:"Email confirmed. You will receive matching conference updates."}):result({error:"Confirmation link expired or invalid."},400);
 }
 if(x.action!=="subscribe")return result({error:"Invalid action"},400);
 const email=clean(x.email,254).toLowerCase(),topics=clean(x.topics,160),city=clean(x.city,80);
 if(x.consent!==true||!/^[-+._a-z0-9]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(email)||!topics.split(",").some(v=>v.trim().length>=2))return result({error:"Enter a valid email, topics and consent."},400);
 const stamp=now(),cutoff=new Date(Date.now()-3600000).toISOString(),expire=new Date(Date.now()-48*3600000).toISOString();
 await db.prepare("DELETE FROM conference_alert_subscribers WHERE confirmed=0 AND created_at<?").bind(expire).run();
 await db.prepare("DELETE FROM conference_alert_rate WHERE created_at<?").bind(cutoff).run();
 const publicMessage={message:"If this address is eligible, a confirmation email will be sent. Check your inbox."};
 const old=await db.prepare("SELECT id FROM conference_alert_subscribers WHERE email=?").bind(email).first();if(old)return result(publicMessage);
 const id=crypto.randomUUID(),rate=await db.prepare("INSERT INTO conference_alert_rate(id,created_at) SELECT ?,? WHERE (SELECT COUNT(*) FROM conference_alert_rate WHERE created_at>=?)<20").bind(id,stamp,cutoff).run();
 if(!rate.meta?.changes)return result({error:"Subscription service is busy. Try later."},429);
 const insert=await db.prepare("INSERT OR IGNORE INTO conference_alert_subscribers(id,email,topics,city,created_at) VALUES(?,?,?,?,?)").bind(id,email,topics,city,stamp).run();
 if(!insert.meta?.changes)return result(publicMessage);
 try{await send(env,email,"Confirm your conference alerts","Confirm conference alerts by opening this page and clicking Confirm:\n"+PAGE+"#confirm="+await sign(env,"confirm",id)+"\nIf you did not request alerts, ignore this email.","confirm-"+id)}
 catch{await db.prepare("DELETE FROM conference_alert_subscribers WHERE id=? AND confirmed=0").bind(id).run();return result({error:"Confirmation email could not be sent. Try later."},503)}
 return result(publicMessage,201);
 }catch{return result({error:"Alert service unavailable."},503)}
}
