"""Conservative, source-backed CFP metadata for the public conference directory.

No login, no portal authentication, no guessing of missing years/fees/indexing.
Details from the matching event edition are distinct from title classification.
"""
from __future__ import annotations
import concurrent.futures, datetime as dt, logging, re, urllib.parse
import publication_tracker as pub
import research_quality as quality_tools
import host_institutions as hosts
LOG=logging.getLogger("conference_tracker")
DOMAINS={
 "Computer Science & AI":r"artificial intelligence|\bai\b|machine learning|deep learning|comput(?:er|ing|ational|ation)|data science|information technolog|cyber|informatics|software|intelligent (?:systems|technolog)|internet of things|\biots?\b|digital technolog|pattern recognition|embedded",
 "Engineering & Technology":r"engineer|electrical|electronics|circuit|sensor|microelect|mechanic|manufactur|infrastructur|construction|civil|thermal|robot|industrial|automati|structur|mechanical|port engineering|nanodevice|nano-device|technolog|emergent materials",
 "Business, Finance & Management":r"management|business|finance|financial|economics?|entrepreneur|marketing|commerce|accounting|leadership|intellectual property|operations research",
 "Medicine & Health":r"health|medical|pharma|clinical|medicine|nursing|mental health|dentistry|physio|biomedical|public health",
 "Life Sciences & Biotechnology":r"biology|biological|biotech|microbiolog|genomic|bioenergy|bio energy|life science|biochemistry|environmental mutagen",
 "Chemistry & Materials":r"chemistr|chemical|cataly|material|nano|synthesis|polymer|textile|clothing|pharmaceutical",
 "Physics & Mathematics":r"physics|mathemat|quantum|optimization|solid mechanics|multiphase|fluid|thermal stress|fractional order|astronomy",
 "Environment & Earth Sciences":r"environment|climate|ocean|coastal|earthquake|flood|geograph|geology|river|geo-ai|earth science|blue economy|sustainable|sustainability|renewable energy",
 "Social Sciences & Humanities":r"sociolog|social scien|humanit|psycholog|media|communication|global society|indian knowledge|cultural|culture|history|philosoph|politic|linguist",
 "Arts, Design & Architecture":r"design|architecture|\barts?\b|sanskriti|creative|clothing|textile|urban planning",
 "Education & Research":r"education|pedagog|teaching|academic leadership|research methodology|graduate research|higher education|libraries|library",
 "Law & Forensics":r"\blaw\b|legal|forensic|criminolog|justice",
 "Agriculture & Food":r"agricultur|agronom|food science|horticultur|fisher|animal science",
}
UNCLASSIFIED="Multidisciplinary / Other"
DATE_TOKEN=re.compile(r"(?:(?:\d{1,2}(?:st|nd|rd|th)?[\s./-]+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)[.,\s-]+20\d{2})|(?:(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)[.\s-]+\d{1,2}(?:st|nd|rd|th)?[.,\s-]+20\d{2})|(?:20\d{2}-\d{1,2}-\d{1,2})|(?:\d{1,2}[./-]\d{1,2}[./-]20\d{2}))",re.I)
PAPER_DEADLINE=re.compile(r"\b(?:(?:last\s+date|due\s+date|deadline|cut[- ]?off)\s+(?:for|of|to|of\s+the)\s+(?:the\s+)?(?:submission\s+of\s+(?:full[- ]?(?:length\s+)?(?:papers?|manuscripts?)|papers?|manuscripts?)|(?:full[- ]?(?:length\s+)?(?:papers?|manuscripts?)|papers?|manuscripts?)\s+(?:submission|submit))|(?:full[- ]?(?:length\s+)?(?:papers?|manuscripts?)|papers?|manuscripts?)\s+(?:submission|submissions)\s*(?:deadline|last\s+date|due\s+date|ends|closes|by)?|submission\s+(?:of\s+)?(?:full[- ]?(?:length\s+)?(?:papers?|manuscripts?)|research\s+papers?|papers?|manuscripts?)\s*(?:deadline|last\s+date|due\s+date|ends|closes|by)?|(?:deadline|last\s+date)\s+(?:for\s+)?(?:paper|manuscript)\s+submission)\b",re.I)
ABSTRACT_DEADLINE=re.compile(r"\b(?:abstracts?\s+(?:submission|submissions)(?:\s+(?:deadline|last\s+date|due\s+date|closes|by))?|(?:last\s+date|deadline)\s+(?:of|for)\s+(?:submission\s+of\s+abstracts?|abstract\s+submission)|submission\s+(?:of\s+)?abstracts?(?:\s+(?:deadline|last\s+date|closes|by))?)\b",re.I)
GENERIC_DEADLINE=re.compile(r"\b(?:submission\s+deadline|last\s+date\s+(?:of|for)\s+submission)\b",re.I)
EXCLUDE_DATE=re.compile(r"\b(?:camera[- ]ready|notification|acceptance|rejection|registration|early[- ]bird|payment|copyright|review\s+(?:deadline|notification)|submission\s+(?:opens?|starts?|opening)|(?:opens?|opening\s+date|start(?:ing)?\s+date)\s+(?:for|of)\s+(?:abstract\s+|paper\s+)?submission|start\s+(?:of\s+)?submission|launch|proposal|mini[- ]?symposium|conference\s+dates?|programme|schedule|result)\b",re.I)
EXTENDED=re.compile(r"\b(?:extended|revised|extension|new\s+deadline)\b",re.I)
MONEY=re.compile(r"(?:₹\s*|\bINR\s*|\bRs\.?\s*|\bUSD\s*|US\$\s*|\$\s*|\bEUR\s*|€\s*|\bGBP\s*|£\s*)\d[\d,]*(?:\.\d{1,2})?|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:INR|USD|EUR|GBP|rupees)\b",re.I)
FEE_LABEL=re.compile(r"\b(?:registration\s+(?:fees?|charges?|cost)|(?:student|research scholar|ph\.?d\.?|author|faculty|academician|delegate|participant|attendee|presenter|paper|academicians?|students?|scholars?|delegates?|industry|researcher|scientist)\b)",re.I)
FEE_BAD=re.compile(r"\b(?:bank|account|ifsc|swift|upi|transaction|accommodation|hotel|travel|awards?|prizes?|sponsors?|sponsorships?|publication charges?|apc|extra pages?|per extra page|per day|per night|accommodation|hotel|mailed to)\b",re.I)
MODE_PATTERNS={
 "Hybrid":r"\bhybrid\s+(?:mode|format|conference|event|participation|presentation)|\b(?:mode|format)\s*[:–-]?\s*hybrid\b|\b(?:online\s+(?:and|&|/|or)\s+(?:offline|in.person)|(?:offline|in.person)\s+(?:and|&|/|or)\s+online)\b",
 "Online":r"\bonline\s+(?:mode|format|conference|event|participation|presentation)|\bvirtual\s+(?:mode|format|conference|event)|\b(?:mode|format)\s*[:–-]?\s*(?:online|virtual)\b",
 "In-person":r"\b(?:offline|in.person|physical|onsite|on.site)\s+(?:mode|format|conference|event)|\b(?:mode|format)\s*[:–-]?\s*(?:offline|in.person|physical|onsite|on.site)\b",
}
SUBMIT_LABEL=re.compile(r"\b(?:submit\s+(?:your\s+|a\s+|the\s+)?(?:full\s+|research\s+)?(?:papers?|abstracts?|manuscripts?)|(?:papers?|abstracts?|manuscripts?)\s+submission(?:\s+(?:portal|link|system|form))?|submission\s+(?:portal|link|system|form)|submit\s+now|submit\s+here|cmt\s+submission|easychair\s+submission)\b",re.I)
INSTR_LABEL=re.compile(r"\b(?:call\s+for\s+papers|cfp|author\s+guidelines|submission\s+(?:guidelines|guidance)|paper\s+submission\s+guidelines|instructions\s+for\s+authors)\b",re.I)
TEMPLATE_LABEL=re.compile(r"\b(?:(?:paper|manuscript|abstract|author|conference|ieee|springer|word|latex)\s+(?:format|template|templates)|(?:download|word|latex)\s+(?:the\s+)?template|template\s+(?:download|for\s+(?:paper|abstract))|(?:ms\s+)?word\s+format)\b",re.I)
DATE_NAV=re.compile(r"\b(?:important\s+dates|call\s+for\s+papers|cfp|brochure|paper\s+submission|abstract\s+submission|author\s+guideline|registration\s+fee|registration\s+details|registration\s+information|fee\s+structure|registration)\b",re.I)

def clean(x):return pub.clean(x)
def domains(title):
    result=[k for k,v in DOMAINS.items() if re.search(v,title,re.I)]
    return result or [UNCLASSIFIED]
def evidence(value,url,excerpt,**kw):return {"value":value,"url":url,"excerpt":clean(excerpt)[:250],**kw}
def browser_link(url,base=""):
    """Read-only navigation target: allow submission/registration paths but never credentials or local hosts."""
    try:
        u=urllib.parse.urljoin(base,str(url).strip());p=urllib.parse.urlsplit(u);h=(p.hostname or "").lower()
        if p.scheme not in ("http","https") or p.username or p.password or p.port not in (None,80,443) or not re.fullmatch(r"[a-z0-9.-]+",h) or "." not in h or h.endswith((".local",".internal",".localhost")):return ""
        import ipaddress
        try:ipaddress.ip_address(h);return ""
        except ValueError:pass
        if re.search(r"(?:^|/)(?:login|signin|sign-in|logout)(?:/|$)",p.path,re.I):return ""
        if any(ord(x)<32 for x in u):return ""
        return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path or "/",p.query,p.fragment))
    except (ValueError,TypeError):return ""

def date_values(s,api):
    return list(dict.fromkeys(d.isoformat() for x in DATE_TOKEN.finditer(s) if (d:=api.start_date(x.group(0)))))
def deadline_candidates(page,event,api):
    arr=[]
    for line in page["text"].splitlines():
        line=clean(line)
        if not line:continue
        parts=re.split(r"\s+[·|]\s+",line)
        if len(parts)>1:
            # Two clearly labelled dates in one row are separate fields.
            for part in parts:
                if re.match(r"^deadline\s*:",part,re.I) and re.search(r"abstract",parts[0],re.I):part="Abstract submission "+part
                elif re.match(r"^deadline\s*:",part,re.I) and re.search(r"paper|manuscript",parts[0],re.I):part="Paper submission "+part
                arr.append(part)
        else:arr.append(line)
    out=[]
    for i,l in enumerate(arr):
        if len(l)>500 or EXCLUDE_DATE.search(l):continue
        # Explicit paper/abstract label, not generic registration or camera-ready date.
        if ABSTRACT_DEADLINE.search(l) and PAPER_DEADLINE.search(l):continue # combined ambiguous label
        if ABSTRACT_DEADLINE.search(l) or re.search(r"\babstracts?\b.{0,200}\bbefore\s+the\s+deadline\b",l,re.I):kind="Abstract"
        elif PAPER_DEADLINE.search(l):kind="Paper"
        elif GENERIC_DEADLINE.search(l):kind="Submission (type not stated)"
        else:continue
        # 'submission' alone is allowed only where paired with a date, not unrelated paragraphs/navs.
        ds=date_values(l,api);context=l
        if not ds:
            for n in arr[i+1:i+4]:
                if len(n)>180 or EXCLUDE_DATE.search(n) or PAPER_DEADLINE.search(n) or ABSTRACT_DEADLINE.search(n) or GENERIC_DEADLINE.search(n):break
                if (found:=date_values(n,api)):
                    ds=found;context=context+" | "+n;break
                if not re.search(r"\b(?:extended|deadline|final|last\s+date|submit|full.length|original|manuscripts?|papers?|abstracts?|revised|due)\b",n,re.I):break
                context+=" | "+n
        # Dates must be before conference and plausible within 18 months of conference.
        try:event_date=dt.date.fromisoformat(event["start_date"])
        except ValueError:continue
        ds=[x for x in ds if 0<=(event_date-dt.date.fromisoformat(x)).days<=550]
        if len(ds)==2 and EXTENDED.search(context) and re.search(r"\bfrom\b.{0,120}\bto\b",context,re.I):
            ds=[ds[1]]
        elif len(ds)==2 and not EXTENDED.search(context) and re.search(r"20\d{2}\s*(?:–|—|to|-)\s*(?:[A-Za-z]+[. ]+\d|\d)",context,re.I):
            ds=[max(ds)]
        if len(ds)==1:out.append(evidence(ds[0],page["url"],context,kind=kind,extended=bool(EXTENDED.search(context))))
        elif len(ds)>1:
            # Multiple dates without explicit mapping are conflicts, not a latest-date guess.
            out.extend(evidence(d,page["url"],context,kind=kind,extended=False) for d in ds)
    return out

def opening_dates(pages,event,api):
    out={}
    for p in pages:
        arr=[clean(part) for line in p["text"].splitlines() for part in re.split(r"\s+[·|]\s+",line) if clean(part)]
        for i,l in enumerate(arr):
            if len(l)>210 or not re.search(r"\b(?:submission\s+(?:opens?|starts?|opening)|(?:opening|start(?:ing)?)\s+date\s+(?:for|of)\s+(?:abstract\s+|paper\s+|full paper\s+)?submission)\b",l,re.I):continue
            kind="Abstract" if re.search(r"abstract",l,re.I) else "Paper" if re.search(r"paper|manuscript",l,re.I) else "Submission (type not stated)"
            ds=date_values(l,api)
            context=l
            if not ds and i+1<len(arr):ds=date_values(arr[i+1],api);context=l+" | "+arr[i+1]
            if len(ds)==1 and ds[0]<=event["start_date"]:
                if kind not in out:out[kind]=evidence(ds[0],p["url"],context,kind=kind)
                elif out[kind]["value"]!=ds[0]:out[kind]={"kind":kind,"value":"","conflict":True}
    return out

def resolve_deadlines(candidates):
    grouped={}
    for kind in ("Paper","Abstract","Submission (type not stated)"):
        part=[c for c in candidates if c["kind"]==kind]
        if not part:continue
        ext=[c for c in part if c.get("extended")]
        if ext and len({c["value"] for c in ext})==1:part=ext
        unique={c["value"]:c for c in part}
        if len(unique)==1:grouped[kind]=next(iter(unique.values()))
        else:grouped[kind]={"value":"","kind":kind,"conflict":True,"alternatives":list(unique.values())[:6]}
    return grouped

def notification_evidence(pages,event,api):
    candidates=[]
    label=re.compile(r"\b(?:notification of (?:paper |abstract )?acceptance|(?:paper |abstract )?acceptance notification|notification of (?:paper |abstract )?rejection|acceptance (?:of papers|results))\b",re.I)
    for page in pages:
        lines=[clean(v) for v in page["text"].splitlines() if clean(v)]
        for i,line in enumerate(lines):
            if len(line)>240 or not label.search(line):continue
            dates=date_values(line,api)
            context=line
            if not dates and i+1<len(lines) and re.fullmatch(r"[\w ,./–-]{4,65}",lines[i+1]):
                nxt=lines[i+1]
                if not EXCLUDE_DATE.search(nxt) and not GENERIC_DEADLINE.search(nxt):
                    dates=date_values(nxt,api);context+=" | "+nxt
            for date in dates:
                if 0<=(dt.date.fromisoformat(event["start_date"])-dt.date.fromisoformat(date)).days<=550:
                    candidates.append(evidence(date,page["url"],context))
    unique={x["value"]:x for x in candidates}
    return next(iter(unique.values())) if len(unique)==1 else {"conflict":True,"alternatives":list(unique.values())[:6]} if unique else {}

def current_status(details, today, event_date):
    if event_date<today:return ("Event passed","past","")
    d=details.get("deadlines",{})
    checks=details.get("details_checked_on","")
    try:age=(today-dt.date.fromisoformat(checks)).days
    except (ValueError,TypeError):age=999
    stale=details.get("detail_check")=="stale" or age>7
    # Prioritize abstract prerequisite while it is still upcoming; the full paper
    # deadline alone does not establish eligibility for a new author.
    abstract=d.get("Abstract",{});paper=d.get("Paper",{})
    if abstract.get("conflict") and paper.get("value") and paper["value"]>=today.isoformat():return ("Abstract dates conflict","unknown",paper["value"])
    if abstract.get("value") and abstract["value"]>=today.isoformat():order=("Abstract","Paper","Submission (type not stated)")
    else:order=("Paper","Abstract","Submission (type not stated)")
    for kind in order:
        candidate=d.get(kind)
        if not candidate:continue
        if candidate.get("conflict"):return ("Conflicting dates","unknown","")
        val=candidate.get("value","")
        if not val:continue
        try:remaining=(dt.date.fromisoformat(val)-today).days
        except ValueError:continue
        label="Submission" if kind.startswith("Submission") else kind
        if remaining<0:return (label+" deadline passed","passed",val)
        if stale:return ("Deadline needs recheck","unknown",val)
        entry=details.get("opening_dates",{}).get(kind,{})
        if entry.get("conflict"):return ("Opening date conflicts","unknown",val)
        if entry.get("value") and entry["value"]>today.isoformat():return ("Not yet open","upcoming",val)
        if kind=="Paper" and abstract.get("value") and abstract["value"]<today.isoformat():
            return ("Paper due; abstract deadline passed","conditional",val)
        return (label+" due today" if remaining==0 else label+" open","today" if remaining==0 else "open",val)
    return ("Deadline not found","unknown","")

def scan_fees(page):
    arr=[clean(s) for s in page["text"].splitlines() if clean(s)];out=[]
    for i,l in enumerate(arr):
        if not MONEY.search(l) or len(l)>400 or FEE_BAD.search(l):continue
        if not re.search(r"registration|fee|charges", " ".join(arr[max(0,i-25):i+3]),re.I):continue
        if FEE_LABEL.search(l):
            context=l
        else:
            nearby=arr[max(0,i-1):i]
            # Do not infer a fee from bare numbers or unrelated costs.
            labels=[v for v in nearby if len(v)<125 and FEE_LABEL.search(v) and not MONEY.search(v) and not FEE_BAD.search(v)]
            if not labels:continue
            context=labels[-1]+" | "+l
        if FEE_BAD.search(context):continue
        out.append(evidence(context,page["url"],context))
    return sorted(out,key=lambda x:0 if re.search(r"student|scholar|ph\.?d",x["value"],re.I) else 1)

def scan_mode(page,event):
    text=page["text"]
    # Title or specific conference mode statement; do not equate online registration with online conferences.
    found=[]
    for line in [event["name"]]+text.splitlines():
        if len(line)>700 or re.search(r"online\s+(?:registration|submission|payment)|online\s+(?:learning|education|resource)",line,re.I):continue
        for label,pattern in MODE_PATTERNS.items():
            if re.search(pattern,line,re.I):found.append(evidence(label,page["url"],line))
    return found

def page_links(page):
    result={"submission":[],"instructions":[],"template":[]}
    for raw,label in page.get("links",[]):
        u=browser_link(raw,page["url"]);label=clean(label)
        if not u or not label or len(label)>160 or "/cdn-cgi/l/email-protection" in u:continue
        # The organizer's exact label is evidence. Do not follow or log in to the submission portal.
        if re.search(r"\b(?:previous|past|archive|registration\s+only|reviewer|login|minisymposium|camera.ready|revised\s+paper|closed|if\s+accepted)\b",label,re.I):continue
        if TEMPLATE_LABEL.search(label):kind="template"
        elif INSTR_LABEL.search(label):kind="instructions"
        elif (SUBMIT_LABEL.search(label) or re.search(r"submit\s+(?:via|using|through)\s+(?:cmt|easychair|portal)|open\s+(?:official\s+)?submission\s+form",label,re.I)) and not re.search(r"guideline|instruction|guidance|deadline|dates?|registration",label,re.I):kind="submission"
        else:continue
        result[kind].append(evidence(label,page["url"],label,target=u))
    arr=[clean(x) for x in page["text"].splitlines() if clean(x)]
    for i,line in enumerate(arr):
        if not re.search(r"(?:abstract|paper|manuscript)\s+submission|submit\s+(?:abstract|paper|manuscript)|send\s+full\s+manuscripts",line,re.I) or len(line)>180:continue
        if re.search(r"deadline|dates?|camera.ready",line,re.I):continue
        for target in re.findall(r"https?://[^\s<>]+",line+" "+(arr[i+1] if i+1<len(arr) else "")):
            u=browser_link(target.rstrip(".,)"),page["url"])
            if u and re.search(r"(?:forms\.gle|docs\.google\.com/forms|cmt3\.research\.microsoft\.com|easychair\.org|openreview\.net)",u,re.I):
                result["submission"].append(evidence(line,page["url"],line,target=u))
    return result

def uniq(items,key="value",max_count=6):
    out=[];seen=set()
    for x in items:
        k=clean(x.get(key,"")).casefold()
        if k and k not in seen:out.append(x);seen.add(k)
        if len(out)>=max_count:break
    return out

def official_index_candidate(u):
    try:
        p=urllib.parse.urlsplit(u);h=(p.hostname or "").lower()
        if p.scheme!="https":return ""
        if h in ("scopus.com","www.scopus.com") and re.search(r"/sourceid/\d+|/source/\d+|sourceId=\d+",u,re.I):return "Scopus"
        if h=="mjl.clarivate.com" and re.search(r"journal-profile|journalprofile",u,re.I):return "Web of Science"
    except ValueError:pass
    return ""

def index_candidates(pages):
    results=[]
    for p in pages:
        for raw,label in p.get("links",[]):
            u=browser_link(raw,p["url"]);kind=official_index_candidate(u)
            if not kind:continue
            label=clean(label)
            # A generic "Scopus", "click here" or logo cannot establish an exact source match.
            if len(re.findall(r"[A-Za-z]+",label))>=3 or re.search(r"\b\d{4}-\d{3}[\dX]\b",label,re.I):
                results.append({"index":kind,"url":u,"source_name":label,"organizer_url":p["url"]})
    return uniq(results,key="url",max_count=2)

def check_index(candidate,cfg,api):
    """Trust neither a marketing claim nor a generic link. Match the exact official source and explicit coverage evidence."""
    try:
        data,final=api.fetch(candidate["url"],cfg)
        if official_index_candidate(final)!=candidate["index"]:return None
        root=api.parse_html(data);body=" ".join(api.lines(root))
        label=candidate["source_name"];title=api.normalized(label)
        issn=re.findall(r"\b\d{4}-\d{3}[\dX]\b",label,re.I)
        source_match=any(i.casefold() in body.casefold() for i in issn) or len(title.split())>=3 and title in api.normalized(body)
        # Official active indexing/coverage must be identifiable; a title match alone does not qualify.
        match=re.search(r"\b(?:coverage\s+(?:years?\s*[:–-]?\s*)?(?:from\s+)?\d{4}\s*(?:-|–|to)\s*(?:present|current)|(?:source\s+)?status\s*[:–-]?\s*active|currently\s+indexed)\b",body,re.I)
        if not source_match or not match or re.search(r"coverage\s+discontinued|status\s*[:–-]?\s*discontinued",body,re.I):return None
        nearby=body[max(0,match.start()-1500):match.end()+1500]
        if not (any(i.casefold() in nearby.casefold() for i in issn) or title in api.normalized(nearby)):return None
        return evidence("Source coverage found",final,match.group(0),index=candidate["index"],source_name=label,scope="Named source only; not confirmation of this conference edition or future paper indexing",checked_on=api.TODAY.isoformat())
    except Exception:return None

def empty_details(event,check="not_checked"):
    return {"hosting_institutions":[],"host_schema":1,"domains":domains(event["name"]),"domain_basis":"Conference title (automatic classification)","deadlines":{},"opening_dates":{},"notification_date":{},"mode":None,"fees":[],"submission_links":[],"instruction_links":[],"template_links":[],"index_verification":[],"index_candidates":[],"detail_check":check,"details_checked_on":""}

def analyze_pages(event,pages,api,cfg=None,check_indexes=True):
    valid=[]
    for page in pages:
        if page.get("text") and pub.event_identity(event["name"],event["start_date"],page["text"],page["url"]):valid.append(page)
    result=empty_details(event,"checked" if valid else "not_event_specific" if pages else "unavailable")
    if not valid:return result
    matcher=(cfg or {}).get("_host_matcher") or hosts.build_matcher({})
    result["hosting_institutions"]=hosts.scan_hosts(event,valid,matcher)
    all_dates=[];fees=[];modes=[];sub=[];instr=[];templates=[]
    for page in valid:
        all_dates+=deadline_candidates(page,event,api);fees+=scan_fees(page);modes+=scan_mode(page,event)
        ls=page_links(page);sub+=ls["submission"];instr+=ls["instructions"];templates+=ls["template"]
    sub.sort(key=lambda x:0 if re.search(r"cmt3\.research\.microsoft\.com|easychair\.org|openreview\.net|forms\.gle|docs\.google\.com/forms|oxfordabstracts\.com",x.get("target",""),re.I) else 1)
    result.update(notification_date=notification_evidence(valid,event,api),deadlines=resolve_deadlines(all_dates),opening_dates=opening_dates(valid,event,api),fees=uniq(sorted(fees,key=lambda x:0 if re.search(r"student|scholar|ph\.?d",x["value"],re.I) else 1),max_count=5),submission_links=uniq(sub,"target",4),instruction_links=uniq(instr,"target",3),template_links=uniq(templates,"target",4),details_checked_on=api.TODAY.isoformat())
    # Hybrid wins over clearly separate online/in-person statements; never guess based on registration.
    mode_names={m["value"] for m in modes}
    if "Hybrid" in mode_names:result["mode"]=next(m for m in modes if m["value"]=="Hybrid")
    elif len(mode_names)==1:result["mode"]=modes[0]
    result["index_candidates"]=index_candidates(valid)
    if check_indexes and cfg:
        result["index_verification"]=[v for c in result["index_candidates"] if (v:=check_index(c,cfg,api))]
        result["ieee_edition"]=quality_tools.ieee_edition(event,valid,api,cfg)
        result["serial_source_matches"]=quality_tools.serial_matches(valid,api)
    return result

def read_page(url,cfg,api):
    raw,final=api.fetch(url,cfg)
    if api.is_document(final,raw):return {"url":final,"text":api.doc_text(raw,final,cfg),"links":[]}
    doc=api.parse_html(raw)
    table_rows=[" | ".join(api.text(cell) for cell in tr.xpath("./th|./td")) for tr in doc.xpath("//tr") if tr.xpath("./td")]
    return {"url":final,"text":"\n".join(api.lines(doc)+table_rows),"links":[(urllib.parse.urljoin(final,a.get("href")),api.text(a)) for a in doc.xpath("//a[@href]")][:1000]}

def child_links(page,cfg,api):
    scored=[]
    for target,label in page["links"]:
        u=api.valid_url(target);t=clean(label);raw=t+" "+urllib.parse.unquote(target).replace("-"," ").replace("_"," ")
        if not u or u==page["url"] or not DATE_NAV.search(raw):continue
        if re.search(r"archive|previous|past\s+edition|login|sign.in|cmt3|easychair|openreview|google\.com/forms|forms\.gle|submit\s+now",raw,re.I):continue
        if not (api.same_institution(u,page["url"]) or api.is_document(u)):continue
        score=5 if re.search(r"important\s+dates|call\s+for\s+papers|cfp|brochure|submission",t,re.I) else 4 if re.search(r"author\s+guideline|registration",t,re.I) else 1
        scored.append((score,u))
    return list(dict.fromkeys(u for _,u in sorted(scored,key=lambda x:-x[0])))[:int(cfg.get("detail_child_pages",3))]

def scan_event(event,cfg,api):
    u=event["external_url"]
    if api.hostname(u) in ("nptel.ac.in","www.nptel.ac.in") and "conferences" in u:return empty_details(event,"not_event_specific")
    pages=[]
    try:
        main=read_page(u,cfg,api);pages.append(main)
        if pub.event_identity(event["name"],event["start_date"],main["text"],main["url"]):
            for child in child_links(main,cfg,api):
                try:pages.append(read_page(child,cfg,api))
                except Exception as e:LOG.debug("Detail page %s: %s",child,e)
    except Exception as e:LOG.debug("Details %s: %s",u,e)
    return analyze_pages(event,pages,api,cfg)

def enrich(rows,state,cfg,api,force=False):
    cache=state.setdefault("detail_cache_v6",{});pending=[]
    cfg=dict(cfg,_host_matcher=hosts.build_matcher(state.get("registry",{})))
    for r in rows:
        key=pub.cache_key(r,api);v=cache.get(key,{})
        try:age=(api.TODAY-dt.date.fromisoformat(v["checked_at"])).days
        except (KeyError,ValueError,TypeError):age=999
        # Shorter refresh for near deadlines; old cache never restamps freshness.
        if not force and 0<=age<int(cfg.get("detail_cache_days",2)) and v.get("data",{}).get("detail_check")=="checked" and v.get("data",{}).get("host_schema")==1 and "serial_source_matches" in v.get("data",{}):r["details"]=v["data"]
        else:
            r["details"]=v.get("data",empty_details(r));pending.append(r)
    def priority(r):
        v=cache.get(pub.cache_key(r,api),{})
        checked=v.get("checked_at","")
        deadlines=v.get("data",{}).get("deadlines",{})
        near=any(api.TODAY.isoformat()<=x.get("value","")<=(api.TODAY+dt.timedelta(days=14)).isoformat() for x in deadlines.values())
        return (not bool(near),checked) if checked else (False,"")
    pending.sort(key=priority)
    budget=int(cfg.get("max_detail_events_per_run",120))
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8,max(1,int(cfg.get("workers",8))))) as pool:
        future={pool.submit(scan_event,r,cfg,api):r for r in pending[:budget]}
        for f in concurrent.futures.as_completed(future):
            r=future[f]
            try:d=f.result()
            except Exception:d=empty_details(r,"unavailable")
            # On transient failure retain last successful data with an explicit stale flag;
            # status filter will not call stale evidence a confirmed open submission.
            old=r["details"]
            if d["detail_check"]=="unavailable" and old.get("detail_check")=="checked":
                d=dict(old,detail_check="stale")
            r["details"]=d;cache[pub.cache_key(r,api)]={"checked_at":api.TODAY.isoformat(),"data":d}
            LOG.info("Details: %s | %s | %s",r["name"][:65],d["detail_check"],d["deadlines"])
    return rows
