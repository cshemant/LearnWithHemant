from pathlib import Path
import argparse,re,shutil
ROOT=Path(__file__).resolve().parents[1]
HEADER=(ROOT/'scripts/conference_header.html').read_text(encoding='utf-8')
FOOTER=(ROOT/'scripts/conference_footer.html').read_text(encoding='utf-8')
CSS=(ROOT/'scripts/conference_styles.css').read_text(encoding='utf-8')
def publish(source):
    s=source.read_text(encoding='utf-8')
    s=s.replace('<style>', '<link rel="stylesheet" href="/style.css"><link rel="icon" href="/brand-logo.png"><link rel="canonical" href="https://learnwithhemant.com/research/conferences/"><style>',1)
    s=s.replace('</style></head><body><main>',CSS+'</style></head><body class="home-v2-body conference-page">'+HEADER+'<main class="conference-main">',1)
    s=s.replace('<div class="controls">','<div class="conference-toolbar"><span id="count" aria-live="polite"></span><button class="reset filter-toggle" id="filter-toggle" type="button" aria-expanded="false" aria-controls="filter-panel">Filters ▾</button></div><section id="filter-panel" hidden><div class="controls">',1)
    s=re.sub(r'<div class="results"><span id="count"[^>]*>.*?</span>', '<div class="results">',s,count=1)
    s=s.replace('<div class="table-shell">','</section><div class="table-shell" tabindex="0" role="region" aria-label="Scrollable conference table">',1)
    s=s.replace('</main><script>','</main>'+FOOTER+'<script>document.getElementById("filter-toggle").addEventListener("click",function(){const p=document.getElementById("filter-panel");p.hidden=!p.hidden;this.setAttribute("aria-expanded",String(!p.hidden));this.textContent=p.hidden?"Filters ▾":"Filters ▴";});</script><script>',1)
    # Keep indexing evidence in expanded details and filters, not in the listing.
    s=s.replace('<th>Indexing</th>', '')
    s=re.sub(r'<td data-label="Indexing">.*?</td>', '', s, flags=re.S)
    s=s.replace('colspan="7"', 'colspan="6"')
    s=re.sub(r'<p class="note">.*?</p>', '', s, flags=re.S)
    s=re.sub(r'(<h1>.*?</h1>\s*<div class="meta">.*?</div>)\s*(<div class="conference-toolbar">.*?</div>)', r'<div class="conference-heading"><div>\1</div>\2</div>', s, count=1, flags=re.S)
    s=s.replace("n+' conference'+(n===1?'':'s')+' · '+open+' open or due today'", "n+' total · '+open+' open/due'")
    s=re.sub(r'<div class="meta">Learn With Hemant · Data refreshed[^<]*</div>', '', s, count=1)
    s=s.replace("</body>", "<script>(function(){const h=document.querySelector('.site-header');function offset(){document.documentElement.style.setProperty('--nav-offset',(h&&['sticky','fixed'].includes(getComputedStyle(h).position)?Math.ceil(h.getBoundingClientRect().height):0)+'px');}offset();window.addEventListener('resize',offset);if(h&&window.ResizeObserver)new ResizeObserver(offset).observe(h);for(const r of document.querySelectorAll('tr.conference')){const b=r.querySelector('.name'),p=document.getElementById(b.getAttribute('aria-controls'));r.classList.add('compact');b.title=b.textContent.trim()+' — click to expand';const c=r.lastElementChild,n=c.querySelectorAll('.claim').length;if(n>1){const m=document.createElement('span');m.className='more-publications';m.textContent='+'+(n-1)+' more';c.append(m);}const sync=()=>r.classList.toggle('expanded',!p.hidden);new MutationObserver(sync).observe(p,{attributes:true,attributeFilter:['hidden']});sync();r.addEventListener('click',e=>{if(!e.target.closest('a,button,input,select')&&!String(window.getSelection()).trim())b.click();});}})();</script></body>", 1)
    dest=ROOT/'research/conferences';dest.mkdir(parents=True,exist_ok=True);(dest/'index.html').write_text(s,encoding='utf-8')
    data=source.with_name('conferences.json')
    if data.exists():shutil.copy2(data,dest/data.name)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);publish(p.parse_args().source)
