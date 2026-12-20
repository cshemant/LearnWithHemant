from pathlib import Path
import argparse,re,shutil,sys,html
import datetime as dt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/conference_tracker'))
import portal_view as portal
import conference_explore as explore
import conference_details as details
import research_quality as quality_tools
import host_institutions as hosts
HEADER=(ROOT/'scripts/conference_header.html').read_text(encoding='utf-8')
FOOTER=(ROOT/'scripts/conference_footer.html').read_text(encoding='utf-8')
CSS=(ROOT/'scripts/conference_styles.css').read_text(encoding='utf-8')
CALENDAR_JS=r"""<script>
(function(){
 function esc(s){return String(s||'').replace(/\\/g,'\\\\').replace(/\r?\n/g,'\\n').replace(/;/g,'\\;').replace(/,/g,'\\,')}
 for(const b of document.querySelectorAll('[data-calendar]'))b.addEventListener('click',()=>{
 const row=b.closest('.detail-row')?.previousElementSibling, data=row?.dataset || document.querySelector('[data-calendar-event]')?.dataset;
 if(!data)return;
 const kind=b.dataset.calendar,day=kind==='deadline'?data.deadline:(data.event||data.calendarEvent);
 const now=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()),part=k=>now.find(v=>v.type===k).value,today=part('year')+'-'+part('month')+'-'+part('day');
 if(!day||day<today||(kind==='deadline'&&(!['open','today'].includes(data.status)||data.stale==='true'||!data.checked||(Date.parse(today)-Date.parse(data.checked))/86400000>7))){alert('No currently confirmed date. Check the organizer.');return;}
 const title=row?.querySelector('.name')?.textContent.trim()||document.querySelector('h1')?.textContent.trim()||'Research conference';
 const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//LearnWithHemant//Research Conferences//EN','BEGIN:VEVENT','UID:'+(data.eventSlug||'conference')+'-'+kind+'@learnwithhemant.com','DTSTAMP:'+new Date().toISOString().replace(/[-:]/g,'').replace(/\.\d+Z$/,'Z'),'DTSTART;VALUE=DATE:'+day.replace(/-/g,''),'SUMMARY:'+esc((kind==='deadline'?'Submission deadline: ':'Conference starts: ')+title),'DESCRIPTION:'+esc('Check official conference information: '+location.href),'END:VEVENT','END:VCALENDAR'];
 const url=URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'],{type:'text/calendar;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download='conference-'+kind+'.ics';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
})();
</script>"""
LIST_JS="""<script>(function(){const h=document.querySelector('.site-header');function offset(){document.documentElement.style.setProperty('--nav-offset',(h&&['sticky','fixed'].includes(getComputedStyle(h).position)?Math.ceil(h.getBoundingClientRect().height):0)+'px');}offset();window.addEventListener('resize',offset);if(h&&window.ResizeObserver)new ResizeObserver(offset).observe(h);for(const r of document.querySelectorAll('tr.conference')){const b=r.querySelector('.name'),p=document.getElementById(b.getAttribute('aria-controls'));r.classList.add('compact');b.title=b.textContent.trim()+' — click to expand';const c=r.lastElementChild,n=c.querySelectorAll('.claim').length;if(n>1){const m=document.createElement('span');m.className='more-publications';m.textContent='+'+(n-1)+' more';c.append(m);}const sync=()=>r.classList.toggle('expanded',!p.hidden);new MutationObserver(sync).observe(p,{attributes:true,attributeFilter:['hidden']});sync();r.addEventListener('click',e=>{if(!e.target.closest('a,button,input,select')&&!String(window.getSelection()).trim())b.click();});}})();</script>"""
def wrap_listing(s,canonical=explore.BASE,heading=None,browse="",category=False):
    if heading:
        s=re.sub(r'<title>.*?</title>', lambda m:'<title>'+html.escape(heading)+' | Learn with Hemant</title>',s,count=1)
        s=re.sub(r'<h1>.*?</h1>',lambda m:'<h1>'+html.escape(heading)+'</h1>',s,count=1)
        s=re.sub(r'<meta name="description" content="[^"]*">',lambda m:'<meta name="description" content="'+html.escape(heading+' in India, with university hosts, official sources and submission dates.',quote=True)+'">',s,count=1)
    s=s.replace('<style>', '<link rel="stylesheet" href="/style.css"><link rel="icon" href="/brand-logo.png"><link rel="canonical" href="'+canonical+'"><style>',1)
    s=s.replace('</style></head><body><main>',CSS+'</style></head><body class="home-v2-body conference-page">'+HEADER+'<main class="conference-main">',1)
    search=re.search(r'<div class="control search">.*?</div>',s,re.S)
    search_markup=search.group(0) if search else ''
    if search:s=s[:search.start()]+s[search.end():]
    s=s.replace('<div class="controls">','<div class="conference-toolbar"><span id="count" aria-live="polite"></span><button class="reset filter-toggle" id="filter-toggle" type="button" aria-expanded="false" aria-controls="filter-panel">Filters ▾</button></div><section id="filter-panel" hidden><div class="controls">',1)
    s=re.sub(r'<div class="results"><span id="count"[^>]*>.*?</span>', '<div class="results">',s,count=1)
    s=s.replace('<div class="table-shell">','</section><div class="table-shell" tabindex="0" role="region" aria-label="Scrollable conference table">',1)
    s=s.replace('<th>Indexing</th>','')
    s=re.sub(r'<td data-label="Indexing">.*?</td>','',s,flags=re.S)
    s=s.replace('colspan="7"','colspan="6"')
    s=re.sub(r'<p class="note">.*?</p>','',s,flags=re.S)
    s=re.sub(r'(<h1>.*?</h1>\s*<div class="meta">.*?</div>)\s*(<div class="conference-toolbar">.*?</div>)',r'<div class="conference-heading"><div>\1</div>\2</div>',s,count=1,flags=re.S)
    s=s.replace("n+' conference'+(n===1?'':'s')+' · '+open+' open or due today'","n+' total · '+open+' open/due'")
    s=re.sub(r'<div class="meta">Learn With Hemant · Data refreshed[^<]*</div>','',s,count=1)
    quick='<div class="conference-quick"><div class="quick-options" aria-label="Submission filters"><button type="button" data-quick="" aria-pressed="true">All</button><button type="button" data-quick="open" aria-pressed="false">Open</button><button type="button" data-quick="7" aria-pressed="false">Due in 7 days</button><button type="button" data-quick="30" aria-pressed="false">Due in 30 days</button></div>'+search_markup+'<a class="conference-submit" href="/research/conferences/tools/">Research tools</a><a class="conference-submit" href="/research/conferences/submit/">Submit conference</a></div>'
    if category and heading and 'publication claims' in heading:quick+='<p class="muted">Organizer claims are not a guarantee of publication or indexing. Check the evidence in each event.</p>'
    if category and heading and 'INR fee' in heading:quick+='<p class="muted">At least one advertised registration fee fits this range. Eligibility, tax and publication charges may differ.</p>'
    if category:quick='<a class="conference-back" href="/research/conferences/">All conferences</a>'+quick
    s=s.replace('<section id="filter-panel" hidden>',quick+'<section id="filter-panel" hidden>',1)
    toggle="<script>document.getElementById('filter-toggle').addEventListener('click',function(){const p=document.getElementById('filter-panel');p.hidden=!p.hidden;this.setAttribute('aria-expanded',String(!p.hidden));this.textContent=p.hidden?'Filters ▾':'Filters ▴';});</script>"
    s=s.replace('</main><script>',browse+'</main>'+FOOTER+toggle+'<script>',1)
    return s.replace("</body>",LIST_JS+CALENDAR_JS+"</body>",1)
def wrap_event(r,canonical,structured):
    e=html.escape
    status,group,day=details.current_status(r["details"],explore.today(),dt.date.fromisoformat(r["start_date"]))
    title=e(r["name"]);desc=e(f'{r["name"]} — conference in {r["location"]}, {r["start_date"]}. Official links, submission and publication evidence.',quote=True)
    slug=portal.event_slug(r)
    panel=portal.details_panel(r).replace(f'<h2>{title}</h2>','',1).replace(f' · <a href="/research/conferences/event/{slug}/">Conference details</a>','',1)
    base=re.search(r'<style>(.*?)</style>',portal.PATTERN,re.S).group(1)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} | Learn with Hemant</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical}"><link rel="stylesheet" href="/style.css"><link rel="icon" href="/brand-logo.png"><style>{base}{CSS}</style>{structured}</head><body class="conference-page home-v2-body">{HEADER}<main class="conference-main" data-calendar-event="{r['start_date']}" data-event-slug="{slug}" data-deadline="{e(day)}" data-status="{group}" data-checked="{e(r["details"].get("details_checked_on",""))}" data-stale="{str(r["details"].get("detail_check")=="stale").lower()}"><a href="/research/conferences/">All conferences</a> · <a href="/research/conferences/tools/#event={slug}">Save or compare</a><h1>{title}</h1><p>{portal.fmt(r['start_date'])} · {e(r['location'])} · {e(status)}</p>{panel}</main>{FOOTER}{CALENDAR_JS}</body></html>"""
def publish(source):
    dest=ROOT/'research/conferences';dest.mkdir(parents=True,exist_ok=True)
    data=source.with_name('conferences.json')
    if not data.exists():raise FileNotFoundError(data)
    rows=explore.load_rows(data)
    if not rows:raise ValueError("No upcoming conferences; website left unchanged")
    rendered=wrap_listing(source.read_text(encoding='utf-8'),browse=explore.browse_links(rows))
    (dest/'index.html').write_text(rendered,encoding='utf-8')
    quality_tools.tools_feed(rows,explore.today(),dest/'research-tools.json',portal,details,hosts)
    shutil.copy2(data,dest/data.name)
    count=explore.generate(dest,rows,wrap_listing,wrap_event)
    print(f"Generated {count} SEO sitemap URLs")
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);publish(p.parse_args().source)
