"""Static, dependency-free student-facing HTML. All data are escaped server-side."""
from __future__ import annotations
import datetime as dt, html, re, urllib.parse, hashlib
import conference_details as det
import publication_tracker as pub
import host_institutions as hosts
import research_quality as quality_tools

def event_slug(r):
    key=(r["external_url"].rstrip("/")+"|"+r["start_date"]+"|"+r["name"].casefold()).encode("utf-8")
    slug=re.sub(r"[^a-z0-9]+","-",r["name"].lower()).strip("-")[:65].rstrip("-")
    return (slug or "conference")+"-"+hashlib.sha256(key).hexdigest()[:12]

def e(s):return html.escape(str(s or ""),quote=True)
def fmt(s):
    try:return dt.date.fromisoformat(s).strftime("%d %b %Y")
    except (TypeError,ValueError):return "Not stated"
def a(u,label,title=""):
    u=det.browser_link(u)
    return f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer" title="{e(title)}">{e(label)}</a>' if u else e(label)
def claim_text(r,kind):
    cats=pub.INDEXES if kind=="indexing" else pub.ROUTES
    return "; ".join(f'{c["category"]} ({c["status"]})' for c in r["publication_claims"] if c["category"] in cats) or r[kind]
def claims(r,kind):
    cats=pub.INDEXES if kind=="indexing" else pub.ROUTES
    c=[c for c in r["publication_claims"] if c["category"] in cats]
    if not c:return f'<span class="muted">{e(r[kind])}</span>'
    return "".join(f'<div class="claim">{a(x["url"],x["category"],"Organizer evidence")} <span class="muted">({e(x["status"])})</span></div>' for x in c)

def source_link(x,label="Source"):
    return a(x.get("url",""),label,x.get("excerpt",""))
def detail_links(items,default):
    if not items:return '<span class="muted">Not found on checked pages</span>'
    return "".join(f'<div class="entry">{a(x.get("target",""),x["value"] or default)} <span class="source">{source_link(x,"Organizer source")}</span></div>' for x in items)
def deadline_items(d):
    if not d.get("deadlines"):return '<p class="muted">No reliable submission deadline found.</p>'
    out=[]
    for k,x in d["deadlines"].items():
        if x.get("conflict"):
            alternatives="; ".join(a(v.get("url",""),fmt(v.get("value")),v.get("excerpt","")) for v in x.get("alternatives",[]))
            out.append(f'<p><strong>{e(k)}:</strong> Conflicting dates: {alternatives}. Check with organizer.</p>')
        else:out.append(f'<p><strong>{e(k)} deadline:</strong> {source_link(x,fmt(x["value"]))}</p>')
    for k,x in d.get("opening_dates",{}).items():
        if x.get("value"):out.append(f'<p><strong>{e(k)} opens:</strong> {source_link(x,fmt(x["value"]))}</p>')
    if "Abstract" in d.get("deadlines",{}) and "Paper" in d.get("deadlines",{}):out.append('<p class="muted">If abstract submission is required, the later full-paper deadline may be for accepted abstracts only.</p>')
    return "".join(out)
def host_line(d):
    hh=hosts.hosts(d)
    if not hh:return '<div class="host muted">Not verified</div>'
    return '<div class="host">'+ '<br>'.join(source_link(x,x["value"])+(' <span class="muted">(event institution)</span>' if x["role"]=="Event institution" else '') for x in hh)+'</div>'
def host_details(d):
    hh=hosts.hosts(d)
    if not hh:return '<p class="muted">Hosting institution not found on checked event pages.</p>'
    return "".join(f'<div class="entry"><strong>{e(x["role"])}:</strong> {source_link(x,x["value"])} <span class="muted">· {e(x["type"])}</span>'+ (f' <span class="source">{a(x["type_source"],"UGC type")}</span>' if x.get("type_source") else "")+ ('<div class="muted">Institution identified on its event page; host role not explicit.</div>' if x["role"]=="Event institution" else "")+'</div>' for x in hh)
def notification_html(d):
    n=d.get("notification_date",{})
    if n.get("conflict"):return '<p>Conflicting dates — '+ '; '.join(source_link(x,fmt(x.get("value"))) for x in n.get("alternatives",[]))+'</p>'
    return '<p>'+source_link(n,fmt(n["value"]))+'</p>' if n.get("value") else '<span class="muted">Not stated on checked pages</span>'

def details_panel(r):
    d=r["details"]
    fees=d.get("fees",[])
    fee_html="".join(f'<div class="entry">{e(x["value"])} <span class="source">{source_link(x)}</span></div>' for x in fees) or '<span class="muted">No reliable registration fee found.</span>'
    if fees:fee_html+='<p class="muted">Amounts are organizer-listed fees; check attendee type, registration tier, taxes and any separate publication charges.</p>'
    v=d.get("index_verification",[])
    verification="".join(f'<div class="entry">{a(x["url"],x["index"]+" — "+x["source_name"])} <span class="muted">{e(x["scope"])}</span></div>' for x in v)
    if not verification:verification='<p class="muted">Not independently verified for this edition. Organizer claims are not indexing guarantees.</p>'
    verification+='<div class="link-line">Check official databases: '+a("https://www.scopus.com/sources","Scopus Sources")+' · '+a("https://mjl.clarivate.com/","Web of Science Master Journal List")+' · '+a("https://ieeexplore.ieee.org/","IEEE Xplore")+'</div>'
    ieee=d.get("ieee_edition",{})
    if ieee:verification+='<p>'+source_link(ieee,"IEEE edition match")+' · '+e(ieee.get("scope",""))+'</p>'
    for match in d.get("serial_source_matches",[]):
        verification+='<p>'+source_link(match,match["source_name"])+' · '+e(match["scope"])+'</p>'
    signals=quality_tools.signals(r)
    review='<p class="muted">'+e(" · ".join(signals) if signals else "No evidence gaps flagged by current checks; not an accreditation or guarantee.")+'</p>'
    mode=d.get("mode");mode_html=source_link(mode,mode["value"]) if mode else '<span class="muted">Not explicitly stated</span>'
    ct=r.get("contact","")
    if re.fullmatch(r"[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}",ct):contact=f'<a href="mailto:{e(ct)}">{e(ct)}</a>'
    elif det.browser_link(ct):contact=a(ct,"Organizer contact")
    else:contact=e(ct or "Not stated")
    checked=d.get("details_checked_on");info=f'Details last checked {fmt(checked)}' if checked else "Details not verified from a matching event source"
    if d.get("detail_check")=="stale":info+=" · Refresh failed; prior details may be outdated"
    return f'''<div class="panel">
      <div class="panel-top"><div><h2>{e(r["name"])}</h2><p class="muted">{e(info)}</p></div><div class="official">{a(r["external_url"],"Official conference website")} · <a href="/research/conferences/event/{event_slug(r)}/">Conference details</a> <button type="button" class="reset calendar-button" data-calendar="event">Add event to calendar</button> <button type="button" class="reset calendar-button" data-calendar="deadline">Add deadline to calendar</button></div></div>
      <div class="detail-grid">
        <section><h3>Submission dates</h3>{deadline_items(d)}<h3>Acceptance notification</h3>{notification_html(d)}<h3>Submit paper or abstract</h3>{detail_links(d.get("submission_links",[]),"Submission link")}<h3>Call for papers / guidelines</h3>{detail_links(d.get("instruction_links",[]),"Guidelines")}</section>
        <section><h3>Registration fees</h3>{fee_html}<h3>Conference mode</h3><p>{mode_html}</p><h3>Paper templates</h3>{detail_links(d.get("template_links",[]),"Template")}</section>
        <section><h3>Hosting institution</h3>{host_details(d)}<h3>Publication evidence</h3>{claims(r,"publication")}<h3>Indexing evidence</h3>{claims(r,"indexing")}{verification}<h3>Verification profile</h3>{review}<h3>Organizer contact</h3><p>{contact}</p></section>
      </div>
    </div>'''

def render(items,display_date,today):
    rows=[]
    domains=sorted({v for r in items for v in r["details"]["domains"]})
    institutions=sorted({x["value"] for r in items for x in hosts.hosts(r["details"])},key=str.casefold)
    locations=sorted({r["location"] for r in items})
    def options(vals):return "".join(f'<option value="{e(k)}">{e(k)}</option>' for k in vals)
    for i,r in enumerate(items):
        d=r["details"];status,group,deadline=det.current_status(d,today,dt.date.fromisoformat(r["start_date"]))
        dates=d.get("deadlines",{});opens=d.get("opening_dates",{})
        attrs={"institution-names":"|".join(x["value"] for x in hosts.hosts(d)),"institution-types":"|".join(hosts.types(d)),"tags":"|".join(r["publication_tags"]),"domains":"|".join(d["domains"]),"location":r["location"],"mode":d["mode"]["value"] if d.get("mode") else "Not stated","event":r["start_date"],"event-slug":event_slug(r),"status":group,"deadline":deadline,"checked":d.get("details_checked_on",""),"stale":str(d.get("detail_check")=="stale").lower(),"verified":str(bool(d.get("index_verification"))).lower()}
        for name,kind in (("paper","Paper"),("abstract","Abstract"),("generic","Submission (type not stated)")):
            x=dates.get(kind,{})
            attrs[name]=x.get("value","");attrs[name+"-conflict"]=str(bool(x.get("conflict"))).lower()
            start=opens.get(kind,{})
            attrs[name+"-opens"]=start.get("value","");attrs[name+"-opens-conflict"]=str(bool(start.get("conflict"))).lower()
        at=" ".join(f'data-{k}="{e(v)}"' for k,v in attrs.items())
        mode=attrs["mode"]
        verified='<div class="muted verified">Named source coverage found</div>' if d.get("index_verification") else '<div class="muted verified">Not independently verified</div>' if any(c["category"] in pub.INDEXES for c in r["publication_claims"]) else ""
        publication=claims(r,"publication")
        rows.append(f'''<tr class="conference" {at} id="r{i}">
          <td data-label="Conference"><button type="button" class="name" aria-expanded="false" aria-controls="detail{i}">{e(r["name"])}</button><div class="domain">{e(" · ".join(d["domains"]))}</div><span class="small-link">{a(r["external_url"],"Official website")}</span></td>
          <td data-label="College / University">{host_line(d)}</td>
          <td data-label="Conference date" class="date">{fmt(r["start_date"])}</td>
          <td data-label="Submission"><span class="due-date">{fmt(deadline) if deadline else "—"}</span><div class="submission-status {e(group)}">{e(status)}</div></td>
          <td data-label="Location / mode">{e(r["location"])}<div class="muted">{e(mode)}</div></td>
          <td data-label="Indexing">{claims(r,"indexing")}{verified}</td>
          <td data-label="Publication source">{publication}</td></tr>
          <tr class="detail-row" id="detail{i}" hidden><td colspan="7">{details_panel(r)}</td></tr>''')
    page=PATTERN.replace("__DATE__",e(display_date)).replace("__COUNT__",str(len(items))).replace("__DOMAINS__",options(domains)).replace("__LOCATIONS__",options(locations)).replace("__INSTITUTIONS__",options(institutions)).replace("__PUBS__",options(pub.KEYS)).replace("__ROWS__","\n".join(rows))
    return page

PATTERN='''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Upcoming Research Conferences in India | Learn With Hemant</title>
<meta name="description" content="Find upcoming Indian university and college research conferences, hosting institutions, submission deadlines, publication opportunities, fees, author guidelines and official links.">
<style>
:root{--ink:#172b37;--muted:#667781;--teal:#09657b;--line:#d9e2e6;--pale:#f5f8fa;font:15px/1.45 Arial,sans-serif;background:#fff;color:var(--ink)}*{box-sizing:border-box}body{margin:0}main{max-width:1560px;margin:auto;padding:24px 28px 40px}h1{font-size:28px;line-height:1.25;margin:0 0 6px;font-weight:650}.meta{color:var(--muted);font-size:13px;margin-bottom:20px}.controls{display:flex;align-items:flex-end;gap:10px;flex-wrap:wrap;margin-bottom:12px}.control{display:flex;flex-direction:column;gap:5px;min-width:144px;flex:1}.control.search{flex:1.5;min-width:205px}.control label{font-size:12px;font-weight:600;color:#425b66}input,select,button{font:inherit}input,select{width:100%;background:white;border:1px solid #b7c8d0;color:var(--ink);border-radius:5px;padding:9px;min-height:39px}input:focus,select:focus,button:focus-visible,a:focus-visible{outline:2px solid #0e8da1;outline-offset:2px}.reset{border:1px solid #bacad0;background:white;color:var(--teal);border-radius:5px;cursor:pointer;padding:9px 12px;min-height:39px}.results{display:flex;gap:12px;align-items:center;justify-content:space-between;margin:14px 0 10px;font-size:13px;color:var(--muted);flex-wrap:wrap}.result-actions{display:flex;align-items:center;gap:10px}.result-actions select{min-height:32px;padding:5px 8px;max-width:210px}.table-shell{border:1px solid var(--line);border-radius:6px;overflow:auto}table{width:100%;border-collapse:collapse;min-width:1150px;table-layout:fixed;font-size:14px}th{text-align:left;padding:12px 11px;color:#344d59;background:#edf3f5;font-size:13px;border-bottom:1px solid var(--line)}td{padding:12px 11px;vertical-align:top;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.conference:nth-of-type(4n+3){background:var(--pale)}tr.conference:hover{background:#edf5f6}td.date{white-space:nowrap}a{color:var(--teal);text-decoration:none}a:hover{text-decoration:underline}button.name{color:var(--teal);background:none;border:0;padding:0;text-align:left;cursor:pointer;font-size:14px;font-weight:600;line-height:1.45;overflow-wrap:anywhere}.name:hover{text-decoration:underline}.host{font-size:13px;color:#344d59;font-weight:600;margin-top:3px}.host.muted{font-size:12px;color:var(--muted);font-weight:400}.domain{font-size:12px;color:var(--muted);margin-top:3px}.small-link{font-size:12px;display:inline-block;margin-top:4px}.muted{color:var(--muted);font-size:12px}.claim+.claim{margin-top:4px}.due-date{color:var(--ink);font-weight:600;font-size:13px}.submission-status{font-size:12px;margin-top:3px;color:var(--muted);font-weight:600}.submission-status.open,.submission-status.today{color:#246b41}.submission-status.passed,.submission-status.past{color:#925137}.submission-status.conditional,.submission-status.upcoming{color:#8b650b}.verified{margin-top:5px;font-size:11px}.detail-row td{padding:0;background:#f8fbfc}.panel{padding:18px 20px;border-left:3px solid var(--teal)}.panel-top{display:flex;gap:12px;justify-content:space-between;align-items:flex-start;flex-wrap:wrap}.panel h2{font-size:19px;margin:0 0 5px}.panel h3{font-size:13px;margin:17px 0 5px;color:#344d59}.panel p{margin:4px 0}.detail-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:24px}.entry{font-size:13px;margin-bottom:6px}.source{font-size:11px;white-space:nowrap}.link-line{font-size:12px;margin-top:7px}.official{font-size:13px}.note{color:var(--muted);font-size:12px;margin-top:12px}#empty{padding:26px;text-align:center;color:var(--muted)}[hidden]{display:none!important}
th:nth-child(1){width:26%}th:nth-child(2){width:17%}th:nth-child(3){width:10%}th:nth-child(4){width:13%}th:nth-child(5){width:12%}th:nth-child(6){width:10%}th:nth-child(7){width:12%}
@media(max-width:760px){main{padding:17px 14px}h1{font-size:22px}.controls{gap:8px}.control{min-width:calc(50% - 8px);flex:1 1 42%}.control.search{flex:1 1 100%}.table-shell{overflow:visible;border:0;border-radius:0}table,tbody,tr,td{display:block;min-width:0;width:100%;table-layout:auto}thead{display:none}.conference{padding:12px 12px 10px;border:1px solid var(--line);border-radius:6px;margin:0 0 8px;background:white!important}.conference td{display:grid;grid-template-columns:115px minmax(0,1fr);gap:7px;padding:6px 0;border:0;font-size:13px}.conference td::before{content:attr(data-label);color:var(--muted);font-size:12px;font-weight:600}.conference td:first-child{display:block;padding-top:0;padding-bottom:8px;border-bottom:1px solid var(--line)}.conference td:first-child::before{display:none}.conference td:first-child .name{font-size:15px}.conference td .host,.conference td .submission-status,.conference td .claim,.conference td .muted{grid-column:2}.conference td.date{white-space:normal}.detail-row{margin-top:-8px;margin-bottom:10px;border:1px solid var(--line)}.detail-grid{grid-template-columns:1fr;gap:5px}.panel{padding:12px}.result-actions{flex-wrap:wrap}.results{align-items:flex-start}.result-actions select{max-width:180px}.panel h2{font-size:16px}}
</style></head><body><main>
<h1>Upcoming Research Conferences in India</h1><div class="meta">Learn With Hemant · Data refreshed __DATE__</div>
<div class="controls">
<div class="control search"><label for="search">Search</label><input id="search" type="search" placeholder="Conference, institution, topic or city"></div>
<div class="control"><label for="domain">Research domain</label><select id="domain"><option value="">All disciplines</option>__DOMAINS__</select></div>
<div class="control"><label for="submission">Submission status</label><select id="submission"><option value="">All statuses</option><option value="open">Open / due today</option><option value="today">Due today</option><option value="7">Due in next 7 days</option><option value="30">Due in next 30 days</option><option value="conditional">Paper due; abstract passed</option><option value="upcoming">Not yet open</option><option value="passed">Deadline passed</option><option value="unknown">Unclear / not found</option></select></div>
<div class="control"><label for="publication">Publication / indexing</label><select id="publication"><option value="">All publications</option>__PUBS__<option value="unknown">No claim found</option></select></div>
<div class="control"><label for="location">Location</label><select id="location"><option value="">All locations</option>__LOCATIONS__</select></div>
<div class="control"><label for="mode">Mode</label><select id="mode"><option value="">All modes</option><option>Hybrid</option><option>Online</option><option>In-person</option><option>Not stated</option></select></div>
<button class="reset" id="reset" type="button">Reset</button>
</div>
<div class="results"><span id="count" aria-live="polite">__COUNT__ conferences</span><div class="result-actions"><label for="college">College / University</label><select id="college"><option value="">All colleges / universities</option>__INSTITUTIONS__<option value="__unknown__">Not verified</option></select><label for="institution">Institution type</label><select id="institution"><option value="">All institutions</option><option>IIT</option><option>NIT</option><option>IIIT</option><option>IIM</option><option>Government university</option><option>Private university</option><option>Deemed university</option><option>Other institution</option><option>Not classified</option></select><label for="verification">Index evidence</label><select id="verification"><option value="">All evidence</option><option value="true">Named source coverage found</option><option value="false">Not independently verified</option></select><label for="sort">Sort</label><select id="sort"><option value="opportunity">Open submissions first</option><option value="event">Conference date</option><option value="deadline">Submission deadline</option></select></div></div>
<div class="table-shell"><table aria-label="Upcoming research conferences"><thead><tr><th>Conference</th><th>College / University</th><th>Conference date</th><th>Submission deadline</th><th>Location / mode</th><th>Indexing</th><th>Publication source</th></tr></thead><tbody id="rows">__ROWS__</tbody></table><div id="empty" hidden>No conferences match these filters.</div></div>
<p class="note">Click a conference name for host sources, fees, submission links, templates and evidence. College / University lists source-backed hosts or organizers, not necessarily the physical venue. University types come from the public UGC directory where matched; event institution means the hosting role is not explicit. Research domains are automatically classified from titles. Open means a source-backed deadline has not passed; confirm portal availability and eligibility. Indexing claims do not guarantee publication or indexing.</p>
</main><script>
const $=id=>document.getElementById(id),controls=['search','domain','submission','publication','location','mode','institution','verification','college'],rows=[...document.querySelectorAll('tr.conference')],tbody=$('rows'),empty=$('empty');
function indiaToday(){const p=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());const v=k=>p.find(x=>x.type===k).value;return v('year')+'-'+v('month')+'-'+v('day')}
function dayLabel(iso){if(!iso)return '—';return new Date(iso+'T12:00:00Z').toLocaleDateString('en-GB',{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'})}
function status(row,today){const x=row.dataset;
 if(x.event<today)return ['Event passed','past',''];
 const a=x.abstract,p=x.paper,stale=x.stale==='true'||!x.checked||(Date.parse(today)-Date.parse(x.checked))/86400000>7;
 if(x.abstractConflict==='true'&&p&&p>=today)return ['Abstract dates conflict','unknown',p];
 const order=a&&a>=today?['abstract','paper','generic']:['paper','abstract','generic'];
 for(const k of order){const v=x[k],label=k==='generic'?'Submission':k[0].toUpperCase()+k.slice(1);if(x[k+'Conflict']==='true')return ['Conflicting dates','unknown',''];if(!v)continue;if(v<today)return [label+' deadline passed','passed',v];if(stale)return ['Deadline needs recheck','unknown',v];if(x[k+'OpensConflict']==='true')return ['Opening date conflicts','unknown',v];if(x[k+'Opens']&&x[k+'Opens']>today)return ['Not yet open','upcoming',v];if(k==='paper'&&a&&a<today)return ['Paper due; abstract deadline passed','conditional',v];return [label+(v===today?' due today':' open'),v===today?'today':'open',v];}
 return ['Deadline not found','unknown',''];
}
function refreshStatus(){const today=indiaToday();for(const r of rows){const [label,group,date]=status(r,today);r.dataset.status=group;r.dataset.deadline=date;const el=r.querySelector('.submission-status');el.textContent=label;el.className='submission-status '+group;r.querySelector('.due-date').textContent=dayLabel(date);}}
function detail(r){return $(r.querySelector('.name').getAttribute('aria-controls'))}
function filterRows(){refreshStatus();const q=$('search').value.trim().toLowerCase(),d=$('domain').value,s=$('submission').value,p=$('publication').value,l=$('location').value,m=$('mode').value,it=$('institution').value,v=$('verification').value,c=$('college').value;let n=0,open=0;const today=indiaToday();
 for(const r of rows){const x=r.dataset,t=x.tags.split('|').filter(Boolean),dom=x.domains.split('|');const matches=(!q||(r.textContent+' '+detail(r).textContent).toLowerCase().includes(q))&&(!d||dom.includes(d))&&(!s||(s==='open'?['open','today'].includes(x.status):['7','30'].includes(s)?(['open','today'].includes(x.status)&&x.deadline&&(Date.parse(x.deadline)-Date.parse(today))/86400000<=Number(s)):x.status===s))&&(!p||(p==='unknown'?!t.length:t.includes(p)))&&(!l||x.location===l)&&(!m||x.mode===m)&&(!it||x.institutionTypes.split('|').includes(it))&&(!c||(c==='__unknown__'?!x.institutionNames:x.institutionNames.split('|').includes(c)))&&(!v||x.verified===v)&&x.status!=='past';r.hidden=!matches;if(!matches){detail(r).hidden=true;r.querySelector('.name').setAttribute('aria-expanded','false')}if(matches){n++;if(['open','today'].includes(x.status))open++;}}
 $('count').textContent=n+' conference'+(n===1?'':'s')+' · '+open+' open or due today';empty.hidden=n!==0;
 for(const b of document.querySelectorAll('[data-quick]')){b.setAttribute('aria-pressed',String(b.dataset.quick===s))}
 const all=rows.filter(r=>r.dataset.status!=='past'),openAll=all.filter(r=>['open','today'].includes(r.dataset.status)).length;
 const allBtn=document.querySelector('[data-quick=""]'),openBtn=document.querySelector('[data-quick="open"]');
 if(allBtn)allBtn.textContent='All ('+all.length+')';if(openBtn)openBtn.textContent='Open ('+openAll+')';
 const sort=$('sort').value;for(const r of [...rows].sort((a,b)=>{if(sort==='opportunity'){const rank=r=>['open','today'].includes(r.dataset.status)?0:1;const diff=rank(a)-rank(b);if(diff)return diff;if(rank(a)===0)return (a.dataset.deadline||'9999-12-31').localeCompare(b.dataset.deadline||'9999-12-31')||a.dataset.event.localeCompare(b.dataset.event)}const x=sort==='deadline'?(a.dataset.deadline||'9999-12-31'):a.dataset.event,y=sort==='deadline'?(b.dataset.deadline||'9999-12-31'):b.dataset.event;return x.localeCompare(y)||a.dataset.event.localeCompare(b.dataset.event)})){tbody.append(r,detail(r));}
}
for(const id of controls)$(id).addEventListener(id==='search'?'input':'change',filterRows);$('sort').addEventListener('change',filterRows);$('reset').addEventListener('click',()=>{for(const id of controls)$(id).value='';$('sort').value='opportunity';filterRows()});
for(const r of rows){const button=r.querySelector('.name');button.addEventListener('click',()=>{const panel=detail(r);panel.hidden=!panel.hidden;button.setAttribute('aria-expanded',String(!panel.hidden));});}
for(const b of document.querySelectorAll('[data-quick]'))b.addEventListener('click',()=>{$('submission').value=b.dataset.quick;filterRows()});
filterRows();
</script></body></html>'''
