import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../../research/conferences/tools/tools.js',import.meta.url),'utf8');
class El {
 constructor(){this.children=[];this.attrs={};this.value='';this.checked=false;this.hidden=false;this.textContent=''}
 append(...els){this.children.push(...els)}
 replaceChildren(...els){this.children=els}
 setAttribute(a,v){this.attrs[a]=v}
}
const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,new El());return elements.get(id)};
get('open').checked=true;
const day=new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const base={host:'Test University',location:'Jaipur',date:day,deadline:day,checked:day,status:'today',topics:['AI'],publication:[],indexing:[],fees:[],signals:[],mode:'Hybrid'};
const items=[{...base,id:'quantum-123456789abc',name:'Quantum physics'},{...base,id:'machine-123456789abd',name:'Machine learning'}];
let saved='[]';
vm.runInNewContext(source,{document:{getElementById:get,createElement:()=>new El()},localStorage:{getItem:()=>saved,setItem:(k,v)=>saved=v},Intl,Date,URLSearchParams,location:{hash:''},fetch:async()=>({ok:true,json:async()=>({as_of:day,items})})});
await new Promise(resolve=>setImmediate(resolve));
assert.equal(get('rows').children.length,2);
get('paper').value='Quantum';get('match').onclick();
assert.equal(get('rows').children.length,1);
const actions=get('rows').children[0].children[2];actions.children[0].onclick();
assert.equal(JSON.parse(saved)[0],items[0].id);
get('rows').children[0].children[2].children[1].onclick();
assert.equal(get('comparison').hidden,false);
assert.equal(get('compare-table').children.length,1);
get('remove-all').onclick();assert.equal(get('comparison').hidden,true);
get('clear').onclick();get('saved').onclick();assert.equal(get('rows').children.length,1);
console.log('DOM simulation: title matching, saved watchlist, comparison, clearing passed.');
