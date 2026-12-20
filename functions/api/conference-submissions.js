const response=(body,status=200)=>new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Robots-Tag":"noindex"}});
const clean=(v,max)=>typeof v==='string'&&v.trim().length<=max?v.trim().replace(/\s+/g,' '):'';
function today(){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const v=k=>p.find(x=>x.type===k).value;return v('year')+'-'+v('month')+'-'+v('day')}
async function auth(request,secret){
  if(typeof secret!=='string'||secret.length<24)return false;
  const value=request.headers.get('Authorization')||'';
  if(!value.startsWith('Bearer ')||value.length>512)return false;
  const digest=async s=>new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));
  const [a,b]=await Promise.all([digest(value.slice(7)),digest(secret)]);let d=0;for(let i=0;i<a.length;i++)d|=a[i]^b[i];return d===0;
}
function publicURL(value){
 try{const u=new URL(value);if(u.protocol!=='https:'||u.username||u.password||u.port||!/[a-z]/i.test(u.hostname)||!u.hostname.includes('.')||!/[a-z]{2,}$/i.test(u.hostname)||u.hostname.endsWith('.local')||u.hostname.endsWith('.internal')||u.hostname.endsWith('.localhost'))return '';u.hash='';return u.href.length<=600?u.href:''}catch{return ''}
}
async function body(request){
 if(!(request.headers.get('content-type')||'').includes('application/json'))throw Error('Expected JSON.');
 if(Number(request.headers.get('content-length')||0)>8192)throw Error('Request too large.');
 const reader=request.body?.getReader();if(!reader)throw Error('Missing body.');
 const chunks=[];let total=0;
 while(true){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;if(total>8192){await reader.cancel();throw Error('Request too large.')}chunks.push(value)}
 const all=new Uint8Array(total);let pos=0;for(const c of chunks){all.set(c,pos);pos+=c.length}
 return JSON.parse(new TextDecoder().decode(all));
}
export async function onRequest({request,env}){
 const db=env.CONFERENCE_SUBMISSIONS_DB;
 if(!db)return response({error:'Conference submissions are not enabled yet.'},503);
 const url=new URL(request.url);
 try{
   if(request.method==='GET'){
     const approved=url.searchParams.get('mode')==='approved';
     if(!await auth(request,approved?env.CONFERENCE_EXPORT_TOKEN:env.CONFERENCE_MODERATION_TOKEN))return response({error:'Unauthorized'},401);
     const status=approved?'approved':(url.searchParams.get('status')||'pending');
     if(!['pending','approved','rejected'].includes(status))return response({error:'Invalid status'},400);
     const result=await db.prepare("SELECT id,name,institution,city,event_date,official_url,status,created_at FROM conference_submissions WHERE status=? AND event_date>=? ORDER BY created_at DESC LIMIT 200").bind(status,today()).all();
     return response({items:result.results||[]});
   }
   if(request.method!=='POST')return response({error:'Method not allowed'},405);
   const origin=request.headers.get('Origin');if(origin&&origin!==url.origin)return response({error:'Origin not allowed'},403);
   let x;try{x=await body(request)}catch{return response({error:'Invalid or oversized request.'},400)}
   if(!x||typeof x!=='object'||Array.isArray(x))return response({error:'Invalid request.'},400);
   if(x.action==='moderate'){
      if(!await auth(request,env.CONFERENCE_MODERATION_TOKEN))return response({error:'Unauthorized'},401);
      if(!['approved','rejected'].includes(x.status)||!/^[-a-f0-9]{36}$/.test(x.id||''))return response({error:'Invalid moderation action'},400);
      const r=await db.prepare("UPDATE conference_submissions SET status=? WHERE id=?").bind(x.status,x.id).run();
      return r.meta?.changes ? response({ok:true}):response({error:'Submission not found'},404);
   }
   if(x.honeypot)return response({error:'Invalid submission.'},400);
   const name=clean(x.name,300),institution=clean(x.institution,200),city=clean(x.city,100),date=clean(x.event_date,10),official_url=publicURL(x.official_url);
   const d=new Date(date+'T00:00:00Z');
   const validDate=/^20\d{2}-\d{2}-\d{2}$/.test(date)&&!Number.isNaN(d.valueOf())&&d.toISOString().slice(0,10)===date;
   const horizon=new Date(Date.now()+930*86400000).toISOString().slice(0,10);
   if(name.length<12||institution.length<3||city.length<2||!official_url||!validDate||date<today()||date>horizon)return response({error:'Provide the conference title, institution, Indian city, upcoming start date and public HTTPS website.'},400);
   // Atomic global abuse bound plus duplicate URL/date constraint. No personal identifiers collected.
   const id=crypto.randomUUID();
   const result=await db.prepare("INSERT OR IGNORE INTO conference_submissions (id,name,institution,city,event_date,official_url) SELECT ?,?,?,?,?,? WHERE (SELECT COUNT(*) FROM conference_submissions WHERE created_at >= strftime('%Y-%m-%dT%H:%M:%SZ','now','-1 hour')) < 40").bind(id,name,institution,city,date,official_url).run();
   if(!result.meta?.changes)return response({error:'A matching conference was already submitted, or the hourly submission limit is reached.'},409);
   return response({ok:true,message:'Submitted for review. Publication requires an official-source match.'},201); 
 }catch(e){return response({error:'Conference submission service is currently unavailable.'},503)}
}
