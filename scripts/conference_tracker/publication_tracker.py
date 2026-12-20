"""Conservative publication-claim extraction for upcoming research conferences.
Organizer announcements are NOT independent index verification.
"""
from __future__ import annotations
import concurrent.futures, datetime as dt, re, logging, urllib.parse
LOG=logging.getLogger("conference_tracker")
ROUTES={
 "IEEE Xplore":r"\bIEEE\s*Xplore\b|\bXplore\s+digital\s+library\b",
 "Springer":r"\bSpringer(?:\s+Nature|\s+Singapore)?\b|\b(?:LNCS|LNAI|LNEE|CCIS|Lecture Notes in Computer Science)\b",
 "Elsevier":r"\bElsevier\b|\bProcedia\b",
 "ACM Digital Library":r"\bACM\s+(?:Digital\s+Library|DL)\b",
 "Taylor & Francis":r"\bTaylor\s*(?:&|and)\s*Francis\b",
 "Wiley":r"\bWiley\b",
 "World Scientific":r"\bWorld\s+Scientific\b",
 "COPAL Publishing":r"\bCOPAL\s+Publishing\b",
 "Palgrave Macmillan":r"\bPalgrave\s+Macmillan\b",
 "AIP Proceedings":r"\bAIP(?:\s+Conference\s+Proceedings)?\b",
 "IOP Proceedings":r"\bIOP\s+(?:Conference\s+Series|Publishing)\b",
 "Journal":r"\b(?:journals?|special\s+issues?)\b",
 "Proceedings":r"\b(?:conference\s+proceedings|proceedings|edited\s+volume|book\s+chapters?)\b",
}
INDEXES={"Scopus":r"\bScopus\b","Web of Science":r"\b(?:Web\s+of\s+Science|WoS|SCI(?:E)?\s*[- ]?indexed|ESCI\s*[- ]?indexed)\b"}
KEYS={**ROUTES,**INDEXES}
KEYWORD=re.compile("|".join("(?:"+x+")" for x in KEYS.values()),re.I)
ACTION=re.compile(r"\b(?:publish(?:ed|ing|es)?|publication(?:s)?|appear(?:ing)?|inclusion|include[ds]?|index(?:ed|ing|es)?|submitted|submit(?:ting)?|consider(?:ed|ation)?|recommended|accepted|selected|opportunit(?:y|ies)|proceedings)\b",re.I)
PAPER=re.compile(r"\b(?:papers?|manuscripts?|articles?|contributions?|conference\s+proceedings|conference\s+volume|abstracts?|research\s+work|chapters?)\b",re.I)
FUTURE=re.compile(r"\b(?:will|shall|to\s+be|are\s+to\s+be|may|can\s+be|would|plans?\s+to|planned|proposed|expected|eligible|opportunit(?:y|ies)|publication\s+partner(?:s)?)\b",re.I)
PLAN=re.compile(r"\b(?:will\s+be\s+submitted|submit(?:ted|ting)?\s+(?:for|to)|propos(?:ed|al)|under\s+(?:review|consideration)|subject\s+to\s+(?:approval|acceptance|review|indexing|quality)|approval\s+(?:pending|awaited)|in\s+process|awaiting|consider(?:ed|ation)|may\s+be|expected\s+to|planned|recommended|will\s+be\s+sent|potential\s+collaborations?|efforts\s+will\s+be\s+made|in\s+discussion|plans?\s+to|likely\s+to|being\s+explored|potential)\b",re.I)
SELECT=re.compile(r"\b(?:selected|select|shortlisted|best|extended|high[- ]quality|outstanding|top)\s+(?:full[- ]?length\s+|research\s+|accepted\s+|presented\s+|conference\s+)?(?:papers?|articles?|manuscripts?|contributions?)\b|\b(?:selected|shortlisted)\s+for\b",re.I)
PAST=re.compile(r"\b(?:previous\s+(?:edition|conference|year)|past\s+(?:edition|conference|proceedings)|last\s+year|prior\s+edition|earlier\s+editions?|(?:were|was|have\s+been|had\s+been)\s+(?:published|indexed|included))\b",re.I)
BIO=re.compile(r"\b(?:h-index|h\s+index|citations?|editorial\s+board|serves?\s+as\s+(?:an?\s+)?editor|has\s+published|his\s+publications|her\s+publications|reviewer\s+for|senior\s+member|research\s+interests|faculty\s+profile|keynote\s+speaker|professor\s+at|research\s+papers\s+to\s+his\s+credit|published\s+over\s+\d+)\b",re.I)
NEGATIVE=re.compile(r"\b(?:not\s+(?:be\s+)?(?:published|indexed|included|guaranteed|accepted|submitted)|no\s+(?:guarantee|publication|indexing|assurance)|without\s+(?:publication|indexing)|does\s+not\s+guarantee|not\s+affiliated)\b",re.I)
PUBLICATION_HEADING=re.compile(r"^(?:publication(?:s|\s+(?:opportunit(?:y|ies)|details|plan|partners?|policy|information))?|(?:conference\s+)?proceedings|paper\s+publication|journal\s+publication|publication\s+and\s+indexing|indexing|publication\s+outcomes)\s*[:\-]?$",re.I)
LINK_LABEL=re.compile(r"\b(?:publications?|proceedings|call\s+for\s+papers|cfp|brochure|author\s+guidelines|paper\s+submission|journal\s+publication|conference\s+flyer)\b",re.I)
STOP=set('the a an and or on in for of to at with first second third international national conference congress convention symposium colloquium meeting research annual jubilee platinum india indian'.split())
def clean(s):return re.sub(r"\s+"," ",str(s or "")).strip()
def words(s):return re.findall(r"[a-z0-9]+",str(s).casefold())
def event_identity(title, date, body, url=""):
    """Require title distinctive-word overlap or a distinctive acronym, plus edition year."""
    title_words={w for w in words(title) if len(w)>=3 and not w.isdigit() and w not in STOP}
    hay=set(words(body+" "+urllib.parse.unquote(url)))
    acronyms=re.findall(r"\b[A-Z][A-Z0-9]{3,}\b",title)
    acronyms=[x.lower() for x in acronyms if x not in {"IEEE","ACM","UGC","INDIA","IIT","NIT","ISBN","ISSN","SCIENCE"}]
    lexical=bool(title_words and len(title_words&hay)/len(title_words)>=.65)
    acronym=any(a in hay for a in acronyms)
    year=str(date)[:4]
    return bool((lexical or acronym) and year in hay)
def snippet(s,term):
    m=re.search(term,s,re.I)
    if not m:return ""
    # A brief contextual excerpt, not the whole source paragraph.
    ls=s[:m.start()].split()[-10:]; rs=s[m.start():].split()[:13]
    return clean(" ".join(ls+rs))[:230]
def clauses(s):
    # Keep paragraph-local context but split distinct sentence/semicolon clauses.
    return [clean(x) for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\s*;\s*",s) if clean(x)]
def classify_text(body,url):
    """Return positive source-backed claims; never infer solely from a logo."""
    lines=[clean(x) for x in str(body).splitlines() if clean(x)]
    out={}
    for i,line in enumerate(lines):
        if not KEYWORD.search(line):continue
        if len(line)>1800:continue
        # Join PDF line wraps and adjacent short publication labels; avoid merging
        # unrelated paragraphs where possible.
        prev=lines[i-1] if i else ""; nxt=lines[i+1] if i+1<len(lines) else ""
        heading=any(PUBLICATION_HEADING.fullmatch(x) for x in lines[max(0,i-3):i])
        context=line
        if len(line)<100 and prev and len(prev)<220 and (PAPER.search(prev) or ACTION.search(prev) or PUBLICATION_HEADING.fullmatch(prev)) and not re.search(r"[.!?]$",prev):
            context=prev+" "+context
        if len(line)<160 and nxt and len(nxt)<240 and not re.search(r"[.!?]$",line) and not PUBLICATION_HEADING.fullmatch(nxt):
            context+=" "+nxt
        for s in clauses(context):
            if not KEYWORD.search(s) or BIO.search(s) or NEGATIVE.search(s):continue
            # A current publication plan may refer to previous editions as context.
            if PAST.search(s) and not re.search(r"\b(?:plans?\s+to|will|shall|may)\b",s[:PAST.search(s).start()],re.I):continue
            if not ACTION.search(s):continue
            if re.search(r"\b(?:travel\s+award|student\s+award|best\s+paper\s+award|registration\s+form|https?\s*:|www\.)\b",s,re.I):continue
            # Need both publication action and event-paper context, or an
            # explicit publication heading with forward-looking language.
            if not PAPER.search(s) or not (FUTURE.search(s) or re.search(r"\b(?:accepted|selected|presented|registered)\b",s,re.I)):
                continue
            # A paper submission instruction is not a publisher commitment.
            if not re.search(r"\b(?:publish\w*|publication\w*|appear\w*|index\w*|proceedings|inclusion|consider\w*|submitted\s+to|submitted\s+for)\b",s,re.I):continue
            if re.search(r"\b(?:referenc(?:es|ing)|citation\s+style|literature\s+review|paper\s+template|formatting\s+guidelines)\b",s,re.I):continue
            for k,pattern in KEYS.items():
                m=re.search(pattern,s,re.I)
                if not m:continue
                near=s[max(0,m.start()-135):m.end()+105]
                if NEGATIVE.search(near):continue
                if PAST.search(near) and not re.search(r"\b(?:plans?\s+to|will|shall|may)\b",near[:PAST.search(near).start()],re.I):continue
                if k in ROUTES and k not in ("Proceedings","Journal") and not re.search(r"\b(?:publish\w*|publication\w*|proceedings|inclusion|appear\w*)\b",near,re.I):continue
                if k in INDEXES and not re.search(r"\b(?:index(?:ed|ing)?|listed|covered|coverage|inclusion|submitted\s+(?:to|for)|publication)\b",near,re.I):continue
                if k=="Proceedings" and re.search(r"\bproceedings\s+as\s+abstracts\b",near,re.I):continue
                if k=="Proceedings" and re.search(r"\b(?:abstract\s+book|abstracts?\s+only|book\s+of\s+abstracts|abstract\s+proceedings|accepted\s+abstracts|proceedings\s+as\s+abstracts)\b",near,re.I) and not re.search(r"full[- ](?:length|text)\s+papers?",near,re.I):continue
                selected=bool(SELECT.search(near))
                proposed=bool(PLAN.search(near)) or bool(re.search(r"\blikely\s+to\s+be\s+indexed\b",s,re.I))
                if k in INDEXES:
                    status="proposed" if proposed else "organizer claim"
                else:status="planned" if proposed else "announced"
                if selected:status="selected papers; "+status
                evidence=snippet(s,pattern)
                if not evidence:continue
                claim={"category":k,"status":status,"url":url,"excerpt":evidence}
                # Preserve the most qualified meaning. Multiple statuses can
                # legitimately exist, but don't repeat the same category.
                old=out.get(k)
                if not old or ("selected papers" in status and "selected papers" not in old["status"]) or ("planned" in status and "planned" not in old["status"]) or ("proposed" in status and "proposed" not in old["status"]):out[k]=claim
    if "Scopus" not in out:
        for i,line in enumerate(lines):
            if re.fullmatch(r"publication\s+partners?",line,re.I) and i+1<len(lines):
                following=lines[i+1]
                if re.fullmatch(r"\(?Scopus[- ]Indexed\s+(?:Proceedings(?:/Journals)?|Journals(?:/Proceedings)?)\)?",following,re.I):
                    out["Scopus"]={"category":"Scopus","status":"organizer claim; scope unspecified","url":url,"excerpt":line+" "+following}
                    break
    return list(out.values())
def candidate_links(doc, url, api, config):
    found=[]
    base_path=urllib.parse.urlsplit(url).path.rstrip("/")
    # Multi-event university URLs must remain in the same event scope.
    directory=base_path.rsplit("/",1)[0] if "." in base_path.rsplit("/",1)[-1] else base_path
    for u,label,_ in api.links(doc,url):
        if not LINK_LABEL.search(label.replace("_"," ")+" "+urllib.parse.unquote(u).replace("-"," ")):continue
        if re.search(r"login|sign.?in|registration|cmt3|easychair|twitter|facebook|linkedin|youtube|archive|previous|past.edition",u+" "+label,re.I):continue
        file=api.is_document(u)
        if not file and not api.same_institution(u,url):continue
        if not file and directory and directory!="/" and not urllib.parse.urlsplit(u).path.startswith(directory+"/") and urllib.parse.urlsplit(u).path.rstrip("/")!=directory:continue
        priority=4 if re.search(r"publication|proceedings",label+" "+u,re.I) else 3 if file else 2
        if u==url:continue
        found.append((priority,u))
    return list(dict.fromkeys(u for _,u in sorted(found,key=lambda x:-x[0])))[:int(config.get("publication_child_pages",2))]
def merge_claims(all_claims):
    out={}
    for c in all_claims:
        old=out.get(c["category"])
        if not old or ("selected papers" in c["status"] and "selected papers" not in old["status"]) or ("planned" in c["status"] and "planned" not in old["status"]) or ("proposed" in c["status"] and "proposed" not in old["status"]):out[c["category"]]=c
    return list(out.values())
def result(claims,check):
    claims=merge_claims(claims)
    # Suppress generic proceedings when a specific proceedings publisher is listed,
    # except when Journal is the only specific route.
    route=[x for x in claims if x["category"] in ROUTES]
    if any(x["category"] not in ("Journal","Proceedings") for x in route) and not any(x["category"]=="Journal" for x in route):route=[x for x in route if x["category"]!="Proceedings"]
    idx=[x for x in claims if x["category"] in INDEXES]
    rank={k:i for i,k in enumerate(KEYS)}
    route.sort(key=lambda x:rank[x["category"]]);idx.sort(key=lambda x:rank[x["category"]])
    def label(x):return f'{x["category"]} ({x["status"]})'
    missing="Not stated" if check=="checked" else "Not checked"
    return {"publication":"; ".join(map(label,route)) or missing,"indexing":"; ".join(map(label,idx)) or missing,
            "publication_claims":sorted(claims,key=lambda x:rank[x["category"]]),"publication_check":check,"publication_tags":list(dict.fromkeys(x["category"] for x in claims))}
def scan_event(r,cfg,api):
    url=r["external_url"]
    if api.hostname(url) in ("nptel.ac.in","www.nptel.ac.in") and "conferences" in url:return result([],"not_event_specific")
    claims=[]; checked=False
    try:
        raw,final=api.fetch(url,cfg)
        if api.is_document(final,raw):
            body=api.doc_text(raw,final,cfg)
            if not body or not event_identity(r["name"],r["start_date"],body,final):return result([],"not_event_specific")
            return result(classify_text(body,final),"checked")
        doc=api.parse_html(raw);body="\n".join(api.lines(doc))
        if not event_identity(r["name"],r["start_date"],body,final):return result([],"not_event_specific")
        checked=True;claims.extend(classify_text(body,final))
        for u in candidate_links(doc,final,api,cfg):
            try:
                raw,child=api.fetch(u,cfg)
                if api.is_document(child,raw):
                    txt=api.doc_text(raw,child,cfg)
                    if not event_identity(r["name"],r["start_date"],txt,child):continue
                else:
                    cd=api.parse_html(raw);txt="\n".join(api.lines(cd))
                    if not event_identity(r["name"],r["start_date"],txt,child):continue
                claims.extend(classify_text(txt,child))
            except Exception as e:LOG.debug("Publication page %s: %s",u,e)
    except Exception as e:LOG.debug("Publication scan %s: %s",url,e)
    return result(claims,"checked" if checked else "unavailable")
def cache_key(r,api):
    return api.normalized(r["name"])+"|"+r["start_date"]+"|"+r["external_url"]
def enrich(rows,state,cfg,api,force=False):
    cache=state.setdefault("publication_cache_v5",{})
    pending=[]
    for r in rows:
        key=cache_key(r,api);entry=cache.get(key,{})
        try:age=(api.TODAY-dt.date.fromisoformat(entry["checked_at"])).days
        except (ValueError,KeyError,TypeError):age=999
        if not force and 0<=age<=int(cfg.get("publication_cache_days",7)) and entry.get("data",{}).get("publication_check")=="checked":
            r.update(entry["data"])
        else:pending.append(r)
    # Scan all pending on first run; afterwards configurable budget. Older
    # unscanned rows are rotated to the front to prevent starvation.
    pending.sort(key=lambda x:cache.get(cache_key(x,api),{}).get("checked_at",""))
    budget=max(0,int(cfg.get("max_publication_events_per_run",120)))
    selected=pending[:budget]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8,max(1,int(cfg.get("workers",8))))) as pool:
        futures={pool.submit(scan_event,r,cfg,api):r for r in selected}
        for f in concurrent.futures.as_completed(futures):
            r=futures[f]
            try:data=f.result()
            except Exception:data=result([],"unavailable")
            r.update(data);cache[cache_key(r,api)]={"checked_at":api.TODAY.isoformat(),"data":data}
            LOG.info("Publication: %s | %s | %s",r["name"][:70],data["publication"],data["indexing"])
    for r in pending[budget:]:r.update(result([],"not_checked"))
    return rows
def self_test():
    p=classify_text("Accepted and presented papers will be submitted for inclusion in IEEE Xplore, subject to approval.\nSelected papers will be considered for publication in Scopus-indexed journals.","https://fixture.test/cfp")
    d=result(p,"checked")
    assert "IEEE Xplore (planned)" in d["publication"],d
    assert "Journal" in d["publication"] and "Scopus" in d["indexing"],d
    assert not classify_text("Dr X has published 120 Scopus indexed journal articles.\nIEEE Xplore\nSpringer logo","https://fixture.test")
    assert not classify_text("Previous edition papers were published in IEEE Xplore.","https://fixture.test")
    assert not classify_text("Accepted papers will not be published in IEEE Xplore.","https://fixture.test")
    assert not classify_text("Please use Springer paper template for submitting papers.","https://fixture.test")
    assert "Scopus" not in result(classify_text("Accepted papers will be published in Springer conference proceedings.","https://fixture.test"),"checked")["indexing"]
    assert not classify_text("Papers published in previous editions were published by Springer.", "https://fixture.test")
    assert not classify_text("Journal Publication Taylor & Francis Book Paper Submission", "https://fixture.test")
    assert not classify_text("Accepted abstracts will be published in the conference abstract proceedings.", "https://fixture.test")
    claims=classify_text("The conference proceedings will be sent for indexing to Scopus.", "https://fixture.test")
    assert any(x["category"]=="Scopus" and x["status"]=="proposed" for x in claims),claims
    claims=classify_text("Springer plans to publish the conference proceedings, as done in previous editions.", "https://fixture.test")
    assert any(x["category"]=="Springer" and x["status"]=="planned" for x in claims),claims
    assert event_identity("International Conference on Quantum Science and Technology (QST 2027)","2027-03-01","QST 2027 Quantum Science and Technology","https://fixture.test")
    assert not event_identity("International Conference on Quantum Science and Technology (QST 2027)","2027-03-01","different conference 2027","https://fixture.test")
