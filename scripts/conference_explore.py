"""Generate discovery pages from the exact published snapshot, without crawling."""
from __future__ import annotations
import datetime as dt
import html
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
import portal_view as portal
import conference_details as details
import host_institutions as hosts
import research_quality as quality_tools

BASE="https://learnwithhemant.com/research/conferences/"
CATEGORIES={
    "computer-science":("Computer Science & AI",lambda r:"Computer Science & AI" in r["details"]["domains"]),
    "artificial-intelligence":("Artificial Intelligence",lambda r:bool(re.search(r"\bartificial intelligence\b|\bmachine learning\b|\bdeep learning\b|\bAI\b",r["name"],re.I))),
    "engineering":("Engineering & Technology",lambda r:"Engineering & Technology" in r["details"]["domains"]),
    "management":("Business, Finance & Management",lambda r:"Business, Finance & Management" in r["details"]["domains"]),
    "ieee":("IEEE publication claims",lambda r:"IEEE Xplore" in r.get("publication_tags",[])),
    "scopus":("Scopus publication claims",lambda r:"Scopus" in r.get("publication_tags",[])),
    "jaipur":("Jaipur",lambda r:bool(re.search(r"\bJaipur\b",r["location"],re.I))),
    "submissions-open":("Open submissions",lambda r:details.current_status(r["details"],today(),dt.date.fromisoformat(r["start_date"]))[1] in ("open","today")),
}
# Region page generated only when location explicitly includes a state or known Rajasthan city.
CATEGORIES["rajasthan"]=("Rajasthan",lambda r:bool(re.search(r"\b(?:Rajasthan|Jaipur|Jodhpur|Udaipur|Kota|Ajmer|Bikaner|Bhilwara|Sikar|Alwar|Pilani)\b",r["location"],re.I)))
CATEGORIES.update({
    "ieee-open":("IEEE publication claims with open submissions",lambda r:"IEEE Xplore" in r.get("publication_tags",[]) and details.current_status(r["details"],today(),dt.date.fromisoformat(r["start_date"]))[1] in ("open","today")),
    "hybrid":("Hybrid conferences",lambda r:(r["details"].get("mode") or {}).get("value")=="Hybrid"),
    "iit-nit-iim":("IIT, NIT and IIM conferences",lambda r:any(re.search(r"\b(?:IIT|NIT|IIM|Indian Institute of (?:Technology|Management)|National Institute of Technology)\b",h["value"],re.I) and h.get("role") in ("Host","Organizer","Co-organizer") for h in hosts.hosts(r["details"]))),
    "fees-under-3000":("Conferences listing an INR fee up to ₹3,000",lambda r:any(n<=3000 for n in quality_tools.fee_amounts(r["details"]))),
})
def today():return dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date()
def esc(v):return html.escape(str(v or ""),quote=True)
def load_rows(data):
    rows=json.loads(data.read_text(encoding="utf-8")).get("conferences",[])
    return [r for r in rows if r.get("start_date","")>=today().isoformat()]
def categories(rows):
    return [(slug,title,subset) for slug,(title,predicate) in CATEGORIES.items() if len(subset:=[r for r in rows if predicate(r)])>=3]
def browse_links(rows):
    links=''.join(f'<a href="/research/conferences/browse/{slug}/">{esc(title)}</a>' for slug,title,_ in categories(rows))
    return '<nav class="conference-browse" aria-label="Browse conferences"><span>Explore:</span> '+links+'</nav>' if links else ''
def jsonld(r):
    # Only include geographic information actually present; never invent venue or end date.
    mode=(r["details"].get("mode") or {}).get("value","")
    if mode not in ("In-person","Hybrid"):return ""
    obj={"@context":"https://schema.org","@type":"Event","name":r["name"],"startDate":r["start_date"],
         "url":BASE+"event/"+portal.event_slug(r)+"/",
         "location":{"@type":"Place","name":r["location"],"address":{"@type":"PostalAddress","addressCountry":"IN"}},
         "eventAttendanceMode":"https://schema.org/"+("MixedEventAttendanceMode" if mode=="Hybrid" else "OfflineEventAttendanceMode")}
    hs=[h for h in hosts.hosts(r["details"]) if h.get("role") in ("Host","Organizer","Co-organizer")]
    if hs:obj["organizer"]=[{"@type":"Organization","name":h["value"]} for h in hs]
    return '<script type="application/ld+json">'+json.dumps(obj,ensure_ascii=False).replace("<","\\u003c")+'</script>'
def generate(dest,rows,wrap_listing,wrap_event):
    urls=[BASE,BASE+"tools/"]
    manifest_path=dest/"generated-pages.json"
    try:old=json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError,ValueError):old={}
    new={}
    links=browse_links(rows)
    for slug,title,subset in categories(rows):
        rel=f"browse/{slug}/index.html";url=BASE+f"browse/{slug}/"
        heading=f"Research conferences: {title}"
        source=portal.render(subset,today().strftime("%d %b %Y"),today())
        content=wrap_listing(source,url,heading,links,True)
        path=dest/rel;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content,encoding="utf-8")
        urls.append(url);new[rel]=heading
    for r in rows:
        slug=portal.event_slug(r);rel=f"event/{slug}/index.html";url=BASE+f"event/{slug}/"
        path=dest/rel;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(wrap_event(r,url,jsonld(r)),encoding="utf-8")
        urls.append(url);new[rel]=r["name"]
    # Preserve old URLs, but do not serve outdated dates or index empty category pages.
    for rel,title in old.items():
        if rel in new or not re.fullmatch(r"(?:browse|event)/[a-z0-9-]+/index\.html",rel):continue
        path=dest/rel;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta name="robots" content="noindex"><title>{esc(title)} | Learn with Hemant</title><main><h1>{esc(title)}</h1><p>This listing is not in the current upcoming conference directory. Check the official organizer for updates.</p><a href="/research/conferences/">Browse upcoming conferences</a></main></html>',encoding="utf-8")
        new[rel]=title
    manifest_path.write_text(json.dumps(new,ensure_ascii=False,indent=2),encoding="utf-8")
    ns="http://www.sitemaps.org/schemas/sitemap/0.9";ET.register_namespace("",ns)
    root=ET.Element("{"+ns+"}urlset")
    for url in urls:
        element=ET.SubElement(root,"{"+ns+"}url");ET.SubElement(element,"{"+ns+"}loc").text=url
    ET.ElementTree(root).write(dest/"sitemap.xml",encoding="utf-8",xml_declaration=True)
    return len(urls)
