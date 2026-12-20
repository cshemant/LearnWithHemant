"""Conservative evidence signals, document recovery and public research-tool feed."""
import re
import datetime as dt
import urllib.parse
import json
import os, threading, urllib.request

def retryable(report):
    return bool("failed" in report.get("status","") and re.search(r"timeout|DNS failure|connection failure|HTTP 5\d\d|TLS/certificate",report.get("error",""),re.I) and not re.search(r"robots|429|403|non-public",report.get("error",""),re.I))

def alternate_home(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme not in ("http","https") or not p.hostname:return ""
    h=p.hostname
    # Only try the usual same-institution www variant over validated TLS.
    return urllib.parse.urlunsplit(("https",h[4:] if h.startswith("www.") else "www."+h,p.path,p.query,""))

def canonical_event_url(url):
    p=urllib.parse.urlsplit(url)
    q=urllib.parse.urlencode(sorted((k,v) for k,v in urllib.parse.parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in ("fbclid","gclid")))
    return urllib.parse.urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path.rstrip("/") or "/",q,""))

def ieee_url(url):
    p=urllib.parse.urlsplit(url)
    return p.scheme=="https" and p.hostname in ("www.ieee.org","ieee.org","conferences.ieee.org","events.ieee.org") and bool(re.search(r"conference|event",p.path,re.I))

def ieee_edition(event,pages,api,cfg):
    import publication_tracker as pub
    urls=[p["url"] for p in pages if ieee_url(p["url"])]
    urls.extend(api.valid_url(u,p["url"]) for p in pages for u,label in p.get("links",[]) if ieee_url(api.valid_url(u,p["url"])))
    for u in list(dict.fromkeys(urls))[:2]:
        try:
            raw,final=api.fetch(u,cfg)
            if not ieee_url(final):continue
            root=api.parse_html(raw)
            # Do not treat a generic listing or IEEE logo as a match.
            heads=" ".join(api.text(h) for h in root.xpath("//h1|//h2|//title"))
            if not api.title_match(event["name"],heads) and not any(api.title_match(event["name"],api.text(h)) for h in root.xpath("//h1|//h2")):continue
            body=" ".join(api.lines(root))
            if not pub.event_identity(event["name"],event["start_date"],body,final):continue
            if not any(api.start_date(v)==dt.date.fromisoformat(event["start_date"]) for v in api.lines(root) if len(v)<180):continue
            return {"url":final,"checked_on":api.TODAY.isoformat(),"scope":"Matching title and start date on IEEE official domain; not a guarantee of future indexing"}
        except Exception:continue
    return {}

_serial_lock=threading.Lock()
_serial_budget=20
_serial_cache={}
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def serial_lookup(issn):
    global _serial_budget
    key=os.environ.get("ELSEVIER_API_KEY","")
    if not key:return {}
    with _serial_lock:
        if issn in _serial_cache:return _serial_cache[issn]
        if _serial_budget<=0:return {}
        _serial_budget-=1
    try:
        req=urllib.request.Request("https://api.elsevier.com/content/serial/title/issn/"+issn+"?view=STANDARD",headers={"X-ELS-APIKey":key,"Accept":"application/json"})
        with urllib.request.build_opener(_NoRedirect()).open(req,timeout=8) as response:
            data=json.loads(response.read(500001))
        entries=data.get("serial-metadata-response",{}).get("entry",[])
        if isinstance(entries,dict):entries=[entries]
        for entry in entries:
            ids=[str(entry.get(k,"")).replace("-","").upper() for k in ("prism:issn","prism:eIssn")]
            title=entry.get("dc:title","");sid=str(entry.get("source-id",""))
            if issn not in ids or not isinstance(title,str) or not title.strip() or not sid.isdigit():continue
            match={"source_name":title,"url":"https://www.scopus.com/sourceid/"+sid,"issn":issn,"scope":"Serial metadata matched; current coverage and future paper indexing not confirmed"}
            with _serial_lock:_serial_cache[issn]=match
            return match
    except Exception:pass
    with _serial_lock:_serial_cache[issn]={}
    return {}

def serial_matches(pages,api):
    if not os.environ.get("ELSEVIER_API_KEY"):return []
    found=[];attempted=set()
    for p in pages:
        for line in p["text"].splitlines():
            if not re.search(r"journal|scopus",line,re.I) or not re.search(r"ISSN",line,re.I):continue
            for n in re.findall(r"\b\d{4}-?\d{3}[\dX]\b",line,re.I):
                issn=n.replace("-","").upper()
                if issn in attempted:continue
                if len(attempted)>=2:return found
                attempted.add(issn)
                match=serial_lookup(issn)
                if match and api.normalized(match["source_name"]) in api.normalized(line):
                    found.append(dict(match,organizer_url=p["url"],checked_on=api.TODAY.isoformat()))
    return found

def fee_amounts(d):
    # ONLY explicit INR amounts per fee evidence entry; exclude discount, taxes, ranges and multi-price entries.
    out=[]
    for e in d.get("fees",[]):
        s=e.get("value","")
        if re.search(r"discount|waiver|tax|GST|range|\bto\b|[%$€£]",s,re.I):continue
        amounts=re.findall(r"(?:INR|Rs\.?|₹)\s*([\d,]+)(?![\d,.])|(?<![\d,.])([\d,]+)\s*(?:INR|Rs\.?)\b",s,re.I)
        if len(amounts)!=1:continue
        try:n=int((amounts[0][0] or amounts[0][1]).replace(",",""))
        except ValueError:continue
        if 0<n<=1000000:out.append(n)
    return out

def signals(r):
    d=r.get("details",{})
    out=[]
    if not d.get("hosting_institutions"):out.append("Hosting institution not identified")
    if not d.get("deadlines"):out.append("Submission deadline not found")
    if any(v.get("conflict") for v in d.get("deadlines",{}).values()):out.append("Conflicting submission dates")
    if any(c.get("category") in ("Scopus","Web of Science") for c in r.get("publication_claims",[])):
        if not d.get("index_verification"):out.append("Indexing claim not independently confirmed")
    if d.get("detail_check")!="checked":out.append("Event evidence needs review")
    return out

def tools_feed(rows,today,path,portal,details,hosts):
    items=[]
    for r in rows:
        d=r["details"];status,group,day=details.current_status(d,today,dt.date.fromisoformat(r["start_date"]))
        items.append({"id":portal.event_slug(r),"name":r["name"],"date":r["start_date"],"deadline":day,"status":group,"status_label":status,
          "host":hosts.label(d),"location":r["location"],"mode":(d.get("mode") or {}).get("value","Not stated"),"topics":d.get("domains",[]),
          "publication":[x for x in r.get("publication_tags",[]) if x not in ("Scopus","Web of Science")],"indexing":[x for x in r.get("publication_tags",[]) if x in ("Scopus","Web of Science")],"fees":[x.get("value","") for x in d.get("fees",[])],
          "official":r["external_url"],"checked":d.get("details_checked_on",""),"verified":bool(d.get("index_verification")),
          "serial_matches":[x["source_name"] for x in d.get("serial_source_matches",[])],"ieee_edition":bool(d.get("ieee_edition")),"signals":signals(r),"extended":any(x.get("extended") for x in d.get("deadlines",{}).values())})
    path.write_text(json.dumps({"as_of":today.isoformat(),"items":items},ensure_ascii=False),encoding="utf-8")
