import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {onRequest} from '../../functions/api/conference-alerts.js';
const db=new DatabaseSync(':memory:');
db.exec(readFileSync(new URL('./admin/alerts.sql',import.meta.url),'utf8'));
const D1={prepare(sql){return {bind(...args){return {async run(){return {meta:{changes:Number(db.prepare(sql).run(...args).changes)}}},async all(){return {results:db.prepare(sql).all(...args)}},async first(){return db.prepare(sql).get(...args)}}}}}};
const env={CONFERENCE_ALERTS_DB:D1,CONFERENCE_ALERT_SIGNING_KEY:'s'.repeat(40),CONFERENCE_ALERT_JOB_TOKEN:'t'.repeat(40),RESEND_API_KEY:'fake',CONFERENCE_ALERT_FROM:'test@example.org'};
const mails=[];
const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
globalThis.fetch=async (url,options)=>{
 if(url==='https://api.resend.com/emails'){mails.push(JSON.parse(options.body));return new Response('{}')}
 assert.ok(url.startsWith('https://learnwithhemant.com/research/conferences/research-tools.json'));
 return new Response(JSON.stringify({as_of:day,items:[{id:'quantum-123456789abc',name:'Quantum conference',host:'Test University',location:'Jaipur',topics:['Physics'],date:day,deadline:day,checked:day,status:'today'}]}));
};
async function req(payload,auth='',override=env){return onRequest({request:new Request('https://learnwithhemant.com/api/conference-alerts',{method:'POST',headers:{'Content-Type':'application/json',Authorization:auth},body:JSON.stringify(payload)}),env:override})}
assert.equal((await req({action:'digest'},'')).status,401);
assert.equal((await req({action:'subscribe'})).status,400);
assert.equal((await req({action:'subscribe'},'',{})).status,503);
const sub={action:'subscribe',email:'researcher@example.org',topics:'quantum',city:'Jaipur',consent:true};
assert.equal((await req(sub)).status,201);
assert.equal(mails.length,1);
assert.equal((await req(sub)).status,200);
assert.equal(mails.length,1);
const confirm=mails[0].text.match(/#confirm=([^\s]+)/)[1];
const auth='Bearer '+env.CONFERENCE_ALERT_JOB_TOKEN;
assert.equal((await req({action:'digest'},auth)).status,200);
assert.equal(mails.length,1);
assert.equal((await req({action:'confirm',token:confirm})).status,200);
assert.equal((await req({action:'digest'},auth)).status,200);
assert.equal(mails.length,2);
assert.equal((await req({action:'digest'},auth)).status,200);
assert.equal(mails.length,2);
const unsub=mails[1].text.match(/#unsubscribe=([^\s]+)/)[1];
assert.equal((await req({action:'unsubscribe',token:unsub})).status,200);
assert.equal(db.prepare('SELECT COUNT(*) AS n FROM conference_alert_subscribers').get().n,0);
console.log('Mocked mail and real in-memory SQLite: opt-in, duplicate prevention, digest authorization, matching, repeat prevention, unsubscribe passed.');
