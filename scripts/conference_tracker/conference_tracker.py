#!/usr/bin/env python3
"""Public, login-free Indian academic conference directory. Optional Brave Search API; official-page verification."""
from __future__ import annotations
import argparse, concurrent.futures, datetime as dt, html as esc, ipaddress, json, logging
import os, re, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, io, shutil, difflib, csv, hashlib
from pathlib import Path
from collections import OrderedDict, Counter
from urllib.robotparser import RobotFileParser
from lxml import html, etree
from pypdf import PdfReader
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.comments import Comment
import publication_tracker as pub
import conference_details as detail
import portal_view as portal
import host_institutions as hosts
import cfp_queue
import organizer_queue
import research_quality as quality_tools

ROOT = Path(__file__).resolve().parent
INDIA_TZ = dt.timezone(dt.timedelta(hours=5, minutes=30), "IST")
TODAY = dt.datetime.now(INDIA_TZ).date()
UA = "LWHConferenceTracker/11.0 (public academic event directory; learnwithhemant.com)"
HEADERS = ["Name","Hosting Institution","Institution Type","Conference Date","Submission Deadline","Submission Status","Research Domain","Location","Mode","Indexing","Publication Source","Submission Link","Registration Fees","Paper Template","External URL","Contact"]
CONF = re.compile(r"\b(?:conference|convention|symposium|congress|colloquium)\b", re.I)
NOT_CONF = re.compile(r"^(?:conference name|conferences?|upcoming conferences?|international conferences?|conference website|conference details|about the conference|conference themes|symposium themes|symposium details|about the symposium|past conferences?|conference committee|call for papers|important dates)$", re.I)
NON_EVENT_LINK = re.compile(r"\b(?:login|sign in|submit paper|register now|registration|reviewer|committee|proceedings|archive|past events|contact us|brochure|speaker|sponsor)\b", re.I)
DEADLINE = re.compile(r"submission|abstract|camera[- ]ready|registration|notification|acceptance|deadline|early[- ]bird|last date|extended", re.I)
FOREIGN = re.compile(r"\b(?:Indonesia|Malaysia|Thailand|Singapore|Zanzibar|Tanzania|Nepal|Bangladesh|Pakistan|Sri Lanka|United States|USA|United Kingdom|Australia|Canada|Germany|France|Japan|China|Dubai|UAE|Russia|Russian Federation|UK|Hong Kong|South Africa)\b",re.I)
ACADEMIC = re.compile(r"\b(?:college|university|universities|institute|institution|IIT|NIT|IIIT|IIM|IISc|NIPER|AIIMS|NFSU|school of|deemed)\b",re.I)
CITIES = sorted(set(("New Delhi|Delhi|Jaipur|Bengaluru|Bangalore|Mumbai|Pune|Chennai|Hyderabad|"
    "Kolkata|Ahmedabad|Gandhinagar|Indore|Bhopal|Lucknow|Kanpur|Varanasi|Roorkee|Haridwar|"
    "Dehradun|Kharagpur|Guwahati|Bhubaneswar|Cuttack|Nagpur|Nashik|Aurangabad|Coimbatore|"
    "Tiruchirappalli|Trichy|Madurai|Vellore|Thanjavur|Kumbakonam|Salem|Kochi|Cochin|"
    "Thiruvananthapuram|Trivandrum|Kozhikode|Calicut|Thrissur|Mangaluru|Mangalore|Mysuru|Mysore|"
    "Belagavi|Hubballi|Dharwad|Surat|Vadodara|Rajkot|Mehsana|Jodhpur|Udaipur|Kota|Ajmer|"
    "Pilani|Sikar|Alwar|Bikaner|Noida|Greater Noida|Ghaziabad|Meerut|Agra|Aligarh|Bareilly|"
    "Prayagraj|Allahabad|Mathura|Gorakhpur|Patna|Gaya|Ranchi|Jamshedpur|Dhanbad|Raipur|"
    "Bilaspur|Bhilai|Chandigarh|Mohali|Ludhiana|Amritsar|Jalandhar|Patiala|Kapurthala|"
    "Gurugram|Gurgaon|Faridabad|Sonipat|Kurukshetra|Hisar|Ambala|Panipat|Shimla|Solan|"
    "Mandi|Dharamshala|Jammu|Srinagar|Leh|Agartala|Shillong|Imphal|Aizawl|Kohima|Gangtok|"
    "Itanagar|Silchar|Dibrugarh|Tezpur|Visakhapatnam|Vizag|Vijayawada|Guntur|Tirupati|"
    "Angamaly|Golaghat|Tapesia|Nellore|Kurnool|Nandyala|Nandyal|Bhilwara|Bhavnagar|Rourkela|Munnar|Kukas|Warangal|Karimnagar|Puducherry|Pondicherry|Goa|Panaji|Ponda|"
    "Port Blair|Manipur|Meghalaya|Sikkim|Mizoram|Nagaland|Tripura|Assam|Bihar|"
    "Rajasthan|Gujarat|Maharashtra|Kerala|Karnataka|Tamil Nadu|Telangana|Andhra Pradesh|"
    "Uttar Pradesh|Madhya Pradesh|West Bengal|Odisha|Punjab|Haryana|Himachal Pradesh|"
    "Uttarakhand|Jharkhand|Chhattisgarh|Arunachal Pradesh|Ladakh|Andaman and Nicobar|Lakshadweep").split("|")),key=len,reverse=True)
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
MONTHS = {m.lower()[:3]:i for i,m in enumerate(["January","February","March","April","May","June","July","August","September","October","November","December"],1)}
LOG = logging.getLogger("conference_tracker")
CACHE_LOCK = threading.Lock()
LAST_HOST = {}
ROBOTS = {}
FETCH_CACHE = OrderedDict()
FETCH_CACHE_BYTES = 0
FETCH_CACHE_LIMIT = 96 * 1024 * 1024
PARSE_STATS = threading.local()

def parse_note(reason):
    counts=getattr(PARSE_STATS,"counts",None)
    if counts is not None:counts[reason]+=1

def process_source_report(source,cfg):
    """Thread-local parser diagnostics: counts are attempts, not unique events."""
    PARSE_STATS.counts=Counter()
    try:
        return process_source(source,cfg),dict(PARSE_STATS.counts)
    finally:
        del PARSE_STATS.counts


def tidy(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()
def normalized(s):
    return re.sub(r"[^a-z0-9]+"," ",tidy(s).casefold()).strip()
def text(node):
    return tidy(" ".join(node.xpath(".//text()[not(ancestor::script)]"))) if node is not None else ""
def lines(node):
    return [tidy(s) for s in node.xpath(".//text()[not(ancestor::script)]") if tidy(s)]
def hostname(url):
    try: return (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError: return ""
def valid_url(url, base=""):
    u=urllib.parse.urljoin(base,tidy(url))
    try:
        p=urllib.parse.urlsplit(u)
        h=(p.hostname or "").lower()
        if p.scheme not in ("http","https") or not h or p.username or p.password or p.port not in (None,80,443): return ""
        if h=="localhost" or h.endswith((".local",".internal",".localhost")) or "." not in h or not re.fullmatch(r"[a-z0-9.-]+",h): return ""
        try:
            ipaddress.ip_address(h)
            return ""  # avoid literal IPs supplied by web pages.
        except ValueError: pass
        if re.search(r"(^|/)(?:login|signin|register|registration)(?:/|$)",p.path,re.I): return ""
        return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path or "/",p.query,""))
    except (ValueError,UnicodeError): return ""
def domain_key(u):
    h=hostname(u)
    return h[4:] if h.startswith("www.") else h
def same_institution(u,v):
    a,b=domain_key(u),domain_key(v)
    if not a or not b:return False
    return a==b or a.endswith("."+b) or b.endswith("."+a)
def plausible_host(name):
    return bool(ACADEMIC.search(tidy(name)))

def public_host_guard(url):
    h=hostname(url)
    if not h or not valid_url(url):
        raise ValueError("Invalid public URL")
    # Reject addresses that resolve to non-public networks. For explicitly
    # configured public sites, proxy-only runtimes may resolve DNS remotely.
    try:
        answers=socket.getaddrinfo(h,443,type=socket.SOCK_STREAM)
    except socket.gaierror:
        if not urllib.request.getproxies(): raise
        return
    if any(not ipaddress.ip_address(a[4][0]).is_global for a in answers):
        raise ValueError("Non-public network address rejected")

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_host_guard(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

OPENER=urllib.request.build_opener(SafeRedirect())

def raw_fetch(url, timeout, max_bytes=5_000_000):
    public_host_guard(url)
    h=hostname(url)
    with CACHE_LOCK:
        start=max(time.monotonic(), LAST_HOST.get(h,0)+1.1)
        LAST_HOST[h]=start
    time.sleep(max(0,start-time.monotonic()))
    req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/json,application/xml;q=0.9,*/*;q=0.5"})
    with OPENER.open(req,timeout=timeout) as res:
        data=res.read(max_bytes+1)
        if len(data)>max_bytes: raise ValueError("Response too large")
        return data,res.geturl()

def fetch(url,cfg, obey_robots=True):
    global FETCH_CACHE_BYTES
    url=valid_url(url)
    if not url: raise ValueError("Invalid URL")
    with CACHE_LOCK:
        if url in FETCH_CACHE:
            FETCH_CACHE.move_to_end(url)
            return FETCH_CACHE[url]
    timeout=int(cfg.get("request_timeout_seconds",14))
    if obey_robots:
        p=urllib.parse.urlsplit(url); origin=f"{p.scheme}://{p.netloc}"
        with CACHE_LOCK: robot=ROBOTS.get(origin)
        if robot is None:
            rp=RobotFileParser(); rp.set_url(origin+"/robots.txt")
            try:
                content,_=raw_fetch(origin+"/robots.txt",timeout,250_000)
                rp.parse(content.decode("utf-8",errors="replace").splitlines())
            except urllib.error.HTTPError as exc:
                if exc.code in (401,403,429): raise ValueError("robots.txt access denied or rate limited") from exc
                if exc.code not in (404,410): raise
                rp.parse([])
            except Exception:
                # Fail closed on unreachable robots; don't bypass site restrictions.
                raise
            with CACHE_LOCK: ROBOTS[origin]=rp
            robot=rp
        if not robot.can_fetch("LWHConferenceTracker",url):
            raise ValueError("robots.txt disallows fetching this URL")
    data,final=raw_fetch(url,timeout, int(cfg.get("max_download_bytes",12_000_000)))
    result=(data,final)
    with CACHE_LOCK:
        if url in FETCH_CACHE:
            FETCH_CACHE_BYTES -= len(FETCH_CACHE.pop(url)[0])
        if len(data) <= FETCH_CACHE_LIMIT:
            FETCH_CACHE[url]=result
            FETCH_CACHE_BYTES += len(data)
            while FETCH_CACHE_BYTES > FETCH_CACHE_LIMIT or len(FETCH_CACHE)>1024:
                _, old = FETCH_CACHE.popitem(last=False)
                FETCH_CACHE_BYTES -= len(old[0])
    return result

def parse_html(data):
    root=html.fromstring(data)
    # Keep JSON-LD scripts for event extraction, discard other noisy scripts.
    for el in root.xpath("//script[not(@type='application/ld+json')]|//style|//noscript|//svg"):
        el.drop_tree()
    return root

def make_date(y,m,d):
    try:return dt.date(int(y), int(m), int(d))
    except (ValueError,TypeError):return None

def start_date(s):
    """Parse explicitly supplied event date/range; never infer a missing year."""
    s=tidy(s).replace("’"," ").replace("–","-").replace("—","-").replace("−","-")
    s=re.sub(r"(?<=\d)\s*(?:st|nd|rd|th)\b","",s,flags=re.I)
    # Day-day month yyyy; day month yyyy; month day-day yyyy.
    patterns=[
        (rf"\b(\d{{1,2}})\s*,\s*\d{{1,2}}\s*(?:&|and|,)\s*\d{{1,2}}\s+({MONTH})\.?\s*,?\s*(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[2].lower()[:3]],m[1])),
        (rf"\b(\d{{1,2}})\s*(?:-|&|and|to)\s*\d{{1,2}}\s+({MONTH})\.?\s*,?\s*(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[2].lower()[:3]],m[1])),
        (rf"\b(\d{{1,2}})\s+({MONTH})\.?\s*(?:-|to)\s*\d{{1,2}}\s+{MONTH}\.?\s*,?\s*(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[2].lower()[:3]],m[1])),
        (rf"\b({MONTH})\.?\s+(\d{{1,2}})\s*(?:-|&|and|to)\s*\d{{1,2}}\s*,?\s*(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[1].lower()[:3]],m[2])),
        (rf"\b(\d{{1,2}})[\s-]+({MONTH})\.?\s*,?\s*[ -]?(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[2].lower()[:3]],m[1])),
        (rf"\b({MONTH})\.?\s+(\d{{1,2}})\s*,?\s*(20\d{{2}})\b",lambda m:make_date(m[3],MONTHS[m[1].lower()[:3]],m[2])),
        (r"\b(20\d{2})-(\d{1,2})-(\d{1,2})(?!\d)(?=\b|T\d)",lambda m:make_date(m[1],m[2],m[3])),
        (r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](20\d{2})\b",lambda m:make_date(m[3],m[2],m[1])),
    ]
    matches=[]
    for pat,fn in patterns:
        for m in re.finditer(pat,s,re.I):
            d=fn(m)
            if d: matches.append((m.start(),-len(m[0]),d))
    return min(matches)[2] if matches else None

def event_date(block, direct=False):
    txt=text(block); arr=lines(block)
    for node in block.xpath(".//*[@itemprop='startDate']"):
        d=start_date(node.get("datetime") or node.get("content") or text(node))
        if d:return d
    # Explicit conference date label, not a submission/registration date.
    for i,val in enumerate(arr):
        if re.fullmatch(r"(?:(?:conference|event|symposium|convention)\s*)?(?:start\s*)?dates?(?:\s*&\s*mode)?\s*:?",val,re.I) and (i==0 or not DEADLINE.search(arr[i-1])):
            d=start_date(" ".join(arr[i+1:i+4])); 
            if d:return d
        # only labels starting with date (not "paper submission date")
        if re.match(r"^(?:(?:conference|event|symposium)\s+)?(?:start\s+)?dates?\s*:",val,re.I):
            d=start_date(" ".join(arr[i:i+3]));
            if d:return d
        if CONF.fullmatch(val) and i>0 and i+1<len(arr) and not DEADLINE.search(arr[i-1]):
            d=start_date(arr[i+1])
            if d:return d
    for m in re.finditer(r"\b(?:conference dates?|event dates?|symposium dates?|dates?)\s*:\s*([^|•]{3,85})",txt,re.I):
        before=txt[max(0,m.start()-40):m.start()]
        if DEADLINE.search(before[-24:]):continue
        d=start_date(m[1])
        if d:return d
    if not direct:
        for v in arr:
            if DEADLINE.search(v):continue
            m=re.search(r"\b(?:conference|symposium|congress|event)\b.{0,100}\b(?:will be held (?:on|from)|takes place (?:on|from)|scheduled (?:on|for))\s+(.{4,75})",v,re.I)
            if m and (d:=start_date(m[1])):return d
    if direct:
        d=labelled_event_date(arr)
        if d:return d
        # A conference landing page often puts its event date immediately
        # below the main title, separate from submission-deadline notices.
        for heading in block.xpath("//h1"):
            if not event_name(text(heading)):continue
            nearby=heading.getnext()
            for _ in range(2):
                if nearby is None:break
                candidate=text(nearby)
                if len(candidate)<150 and not DEADLINE.search(candidate):
                    d=start_date(candidate)
                    if d:return d
                nearby=nearby.getnext()
        for m in re.finditer(r"\b(?:will be held (?:on|from)|to be held (?:on|from)|scheduled (?:for|on)|will take place (?:on|from)|takes place on|scheduled to convene in [^,]{2,60} from|join us on|conference (?:on|from))\s+(.{4,75})",txt,re.I):
            d=start_date(m[1])
            if d:return d
        # Common conference landing-page hero with date and venue only.
        for e in block.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' hero ') or contains(concat(' ',normalize-space(@class),' '),' hero-content ')]"):
            s=text(e)
            if len(s)<2200 and CONF.search(s) and not re.search(r"submission deadline|registration deadline",s,re.I):
                d=start_date(s)
                if d:return d
    return None

def place(raw, city="", *, explicit=False):
    s=tidy(raw)
    if not s or FOREIGN.search(s):return ""
    if re.search(r"\b(?:online only|virtual only|online mode|zoom only|webinar)\b",s,re.I) and not re.search(r"hybrid|on.site|offline",s,re.I):return ""
    if city and re.search(r"\b"+re.escape(city)+r"\b",s,re.I):return city+", India"
    states={"Manipur","Meghalaya","Sikkim","Mizoram","Nagaland","Tripura","Assam","Bihar","Rajasthan","Gujarat","Maharashtra","Kerala","Karnataka","Tamil Nadu","Telangana","Andhra Pradesh","Uttar Pradesh","Madhya Pradesh","West Bengal","Odisha","Punjab","Haryana","Himachal Pradesh","Uttarakhand","Jharkhand","Chhattisgarh","Arunachal Pradesh","Ladakh","Andaman and Nicobar","Lakshadweep"}
    for c in sorted(CITIES,key=lambda v:(v in states,-len(v))):
        if re.search(r"(?<![\w])"+re.escape(c)+r"(?![\w])",s,re.I):
            return c+", India"
    if re.search(r"\bIndia\b",s,re.I) and len(s)<220:
        return s
    if explicit and city:return city+", India"
    return ""

def label_value(root, labels):
    labels={x.casefold() for x in labels}
    for e in root.xpath("//*[not(self::script)]"):
        own=tidy(e.text).casefold().rstrip(":")
        if own not in labels and text(e).casefold().rstrip(":") not in labels:continue
        for ancestor in [e,e.getparent(),e.getparent().getparent() if e.getparent() is not None else None]:
            if ancestor is None:continue
            t=text(ancestor)
            label=text(e)
            if t.casefold().startswith(label.casefold()):
                v=tidy(t[len(label):].lstrip(": "))
                if v and len(v)<300:return v
        sibling=e.getnext()
        if sibling is not None and len(text(sibling))<300 and text(sibling):return text(sibling)
    return ""

def explicit_venue(block,city="",fallback=False):
    v=label_value(block,["Venue","Location","Address","Event Venue","Conference Venue"])
    if v:return place(v,city)
    for node in block.xpath(".//*[@itemprop='location']"):
        p=place(text(node),city)
        if p:return p
    txt=text(block)
    for m in re.finditer(r"\b(?:venue|location)\s*:\s*(.{3,130})",txt,re.I):
        p=place(m[1].split("|")[0],city)
        if p:return p
    # Only use host city when the public page explicitly provides campus/host
    # evidence or when an official 'conferences at this institution' list says so.
    if city and re.search(r"\b(?:at|venue|campus|hosted by)\b.{0,120}\b"+re.escape(city)+r"\b",txt,re.I):
        return city+", India" if not FOREIGN.search(txt[:1200]) else ""
    if fallback and city and not FOREIGN.search(txt):return city+", India"
    return ""

def contact(block, base, event_page=False):
    # Only explicitly public conference-role contact addresses, not personal
    # addresses collected from unrelated faculty/admission directories.
    for a in block.xpath(".//a[@href]"):
        href=tidy(a.get("href"))
        if href.lower().startswith("mailto:"):
            email=href[7:].split("?")[0].strip()
            if re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",email) and re.search(r"conf|event|sympos|congress|ic[a-z0-9]{2,}|secretariat",email.split("@")[0],re.I) and not re.search(r"admission|webmaster|info@|support@",email,re.I):
                return email
        if re.fullmatch(r"(?:conference )?contact(?: us| organizers| chairs)?",text(a),re.I) and (event_page or not a.xpath("ancestor::nav|ancestor::header|ancestor::footer")):
            u=valid_url(href,base)
            if u and same_institution(u,base) and u!=valid_url(base) and (not hostname(base).endswith("inflibnet.ac.in")) and ("contact" in urllib.parse.urlsplit(u).path.lower()):return u
    if event_page:
        for email in re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",text(block)):
            local=email.split("@")[0]
            if re.search(r"conf|congress|sympos|event|secretariat|20(?:26|27|28|29|30)",local,re.I) and not re.search(r"admission|webmaster|support|info",local,re.I):
                return email
    return ""

def non_event_title(s):
    # Specific navigation/committee headings; never reject a genuine subject
    # because its title includes a word such as "awards" or "chair".
    n=normalized(s)
    if re.fullmatch(r"(?:the )?(?:(?:\d+\s*(?:st|nd|rd|th)\s+)?(?:international |national |annual |global )?)?(?:conference|symposium)(?:\s+20\d{2})?",n):return True
    if re.fullmatch(r"(?:conference|symposium) (?:secretariat|contact(?: information)?|organizers?|organisers?|start date.*|end date.*|venue|program(?:me)?|agenda)",n):return True
    if re.fullmatch(r"(?:theme areas|themes|topics|scope|about|objectives) (?:of |for )?(?:the )?(?:conference|symposium)",n):return True
    return bool(re.fullmatch(r"(?:conference |symposium )?(?:awards?|committee|committee members|chair(?:s|person)?|chair convene?r and organi[sz]ing secretar(?:y|ies) s?|chair convene?r organi[sz]ing secretar(?:y|ies) s?|organizing committee|organising committee|organizing secretary|organising secretary|keynote speakers?|advisory committee|technical program committee|technical programme committee|registration fee[s]?|important dates|call for papers|conference themes?|conference tracks?|conference schedule|conference brochure|conference details|conference website)",n)
                or re.match(r"^(?:conference|symposium) (?:chair|convene?r|organi[sz]ing secretar|advisory committee|technical (?:program|programme) committee)\b",n))

def event_name(s):
    s=tidy(s)
    if non_event_title(s):return ""
    return s if not re.search(r"\b(?:cancelled|canceled|postponed indefinitely)\b",s,re.I) and len(s)>=12 and len(s)<=350 and CONF.search(s) and not NOT_CONF.fullmatch(s) and not re.search(r"^(?:about|call for|list of|previous|past|upcoming conferences?\s*$|conference (?:brochure|registration|dates?|theme|tracks?|venue|overview|starts|committee|schedule|details)|symposium (?:themes?|dates?|venue|overview|details))",s,re.I) else ""

def row(name,date,loc,url,ct="",source=""):
    if not name or non_event_title(name):
        parse_note("rejected_title");return None
    if not date:
        parse_note("missing_event_date");return None
    if not loc:
        parse_note("missing_indian_venue");return None
    if not valid_url(url):
        parse_note("invalid_event_url");return None
    if not plausible_date(date):
        parse_note("outside_date_window");return None
    parse_note("accepted_row")
    return dict(name=tidy(name),start_date=date.isoformat(),location=loc,external_url=valid_url(url),contact=tidy(ct),source=source)
def plausible_date(d):
    return TODAY <= d <= TODAY+dt.timedelta(days=930)

def links(root,base):
    for a in root.xpath("//a[@href]"):
        u=valid_url(a.get("href"),base)
        if u and u!=valid_url(base):yield u,text(a),a
def best_link(block,base):
    heading=next((event_name(text(x)) for x in block.xpath(".//h1|.//h2|.//h3|.//h4") if event_name(text(x))),"")
    ancestors=block.xpath("ancestor-or-self::a[@href][1]")
    if ancestors:
        u=valid_url(ancestors[0].get("href"),base)
        if u and not NON_EVENT_LINK.search(text(ancestors[0])[:100]):return u
    if heading:
        for a in block.xpath(".//a[@href]"):
            label=text(a);u=valid_url(a.get("href"),base)
            if u and (title_match(heading,label) or any(title_match(heading,text(h)) for h in a.xpath(".//h1|.//h2|.//h3|.//h4"))):return u
    for a in block.xpath(".//a[@href]"):
        label=text(a); u=valid_url(a.get("href"),base)
        if u and not re.search(r"\.pdf(?:$|\?)",u,re.I) and re.search(r"conference website|more details|read more|visit.*website|official website|view details",label,re.I):return u
    if block.tag=="a":
        u=valid_url(block.get("href"),base)
        if u:return u
    return valid_url(base)

def infymeet_detail(root,url):
    heads=[text(x) for x in root.xpath("//h1|//h2|//h3")]
    h1=[text(e) for e in root.xpath("//h1")]
    name=h1[0] if h1 else ""
    if not name:
        for i,h in enumerate(heads[:-1]):
            if normalized(h)=="event details":
                name=heads[i+1];break
    if not name or NOT_CONF.fullmatch(name):return None
    event_marker=any(re.fullmatch(r"about the (?:conference|symposium|congress)",h,re.I) for h in heads)
    if not event_name(name) and not event_marker:return None
    # The two public INFYMEET page templates use labeled fields or an h1 type.
    v=label_value(root,["Event Type"])
    if v and re.search(r"workshop|seminar|training|webinar",v,re.I) and not re.search(r"conference|symposium",v,re.I):return None
    if re.search(r"^(?:workshop|seminar|training|webinar)",name,re.I):return None
    date=event_date(root)
    if not date:
        date=start_date(label_value(root,["Event Date","Event Date & Mode"]))
    mode=label_value(root,["Event Mode","Mode"])
    if re.search(r"\bonline\b",mode,re.I) and not re.search(r"hybrid|offline",mode,re.I):return None
    venue=label_value(root,["Address"]) or label_value(root,["Venue"])
    organizer=label_value(root,["Organized By","Organizer"])
    loc=place(venue) or place(organizer)
    if not loc:return None
    # INFYMEET is AISHE-verified academic institutions; use the listing's
    # explicit external website, except registration/form links.
    target=url
    for u,t,a in links(root,url):
        if re.search(r"visit (?:conference|event) website",t,re.I) and not re.search(r"forms\.gle|docs\.google\.com/forms",u,re.I):
            target=u;break
    return row(name,date,loc,target,contact(root,url),url)

def parse_infymeet(source,cfg):
    start=source["url"]; pending=[start]; seen=set(); details=set()
    while pending and len(seen)<30:
        page=pending.pop(0)
        if page in seen:continue
        seen.add(page)
        raw,final=fetch(page,cfg); root=parse_html(raw)
        for u,t,a in links(root,final):
            if hostname(u)==hostname(start) and re.search(r"/event/[^/]+/details",u):
                details.add(u)
            if hostname(u)==hostname(start) and "page=" in u and re.search(r"^next|^\d+$",t,re.I) and u not in seen:pending.append(u)
    out=[]; errors=0
    for u in sorted(details):
        try:
            raw,final=fetch(u,cfg);r=infymeet_detail(parse_html(raw), final)
            if r:out.append(r)
        except Exception as ex: LOG.warning("INFYMEET event %s: %s",u,ex); errors+=1
    if not details:raise ValueError("INFYMEET listed no event links; parser may need update")
    if errors:LOG.warning("INFYMEET: %s detail pages could not be fetched",errors)
    return out

def parse_nptel_html(root,url):
    out=[]
    for a in root.xpath("//a[.//h3]"):
        t=text(a)
        if not re.search(r"Institute\s*:",t,re.I) or not re.search(r"Venue\s*:",t,re.I):continue
        title=text(a.xpath(".//h3")[0])
        if not title or NOT_CONF.fullmatch(title):continue
        if re.fullmatch(r"Fun OCaml(?: 20\d{2})?", title,re.I):continue  # public original venue is a non-campus convention centre
        # NPTEL's conference cards may have a named event without 'conference'.
        venue=re.search(r"Venue\s*:\s*(.+?)\s*Date\s*:",t,re.I)
        date=re.search(r"Date\s*:\s*(.+?)(?:More details|$)",t,re.I)
        institute=re.search(r"Institute\s*:\s*(.+?)\s*Venue\s*:",t,re.I)
        if not venue or not date or not institute or not plausible_host(institute[1]):continue
        if re.search(r"\b(?:workshop|webinar|seminar)\b",title,re.I) and not CONF.search(title):continue
        if not CONF.search(title) and re.search(r"workshop|seminar|training",a.get("href",""),re.I):continue
        loc=place(venue[1])
        if not loc and not FOREIGN.search(venue[1]) and len(venue[1])<80 and not re.search(r"online|virtual",venue[1],re.I):
            # Indian institution + NPTEL India conference list; require known city.
            continue
        d=start_date(date[1]);target=valid_url(a.get("href"),url) or url
        years=re.findall(r"(?<!\d)(20\d{2})(?!\d)",title)
        if d and years and str(d.year) not in years:continue
        r=row(title,d,loc,target,"",url)
        if r:out.append(r)
    return out

def parse_nptel(source,cfg):
    pending=[source["url"]]; seen=set(); out=[]
    while pending and len(seen)<20:
        u=pending.pop(0)
        if u in seen:continue
        seen.add(u);raw,final=fetch(u,cfg);root=parse_html(raw)
        out.extend(parse_nptel_html(root,final))
        for url,t,a in links(root,final):
            if same_institution(url,source["url"]) and "find_page=" in url and "status=Upcoming" in url and url not in seen:pending.append(url)
    if not out:raise ValueError("No NPTEL conference cards parsed")
    return out

def json_events(root,source,url):
    def walk(x):
        if isinstance(x,list):
            for y in x:yield from walk(y)
        elif isinstance(x,dict):
            if any("event" in str(v).lower() for v in (x.get("@type",[]) if isinstance(x.get("@type"),list) else [x.get("@type","")])):
                yield x
            for k,v in x.items():
                if isinstance(v,(list,dict)):yield from walk(v)
    out=[]
    for s in root.xpath("//script[@type='application/ld+json']"):
        try:data=json.loads(s.text or "")
        except (ValueError,TypeError):continue
        for x in walk(data):
            if re.search(r"EventCancelled|EventPostponed",str(x.get("eventStatus","")),re.I):continue
            n=event_name(x.get("name",""))
            mode=tidy(x.get("eventAttendanceMode",""))
            if "onlineeventattendancemode" in mode.lower() and "mixed" not in mode.lower():continue
            d=start_date(x.get("startDate",""))
            locobj=x.get("location",{})
            if isinstance(locobj,dict):
                addr=locobj.get("address",{})
                if isinstance(addr,dict):
                    country=addr.get("addressCountry","")
                    if isinstance(country,dict):country=country.get("name","")
                    if country and tidy(country).casefold() not in ("in","india"):continue
                    venue=" ".join(tidy(addr.get(k)) for k in ("addressLocality","addressRegion","addressCountry"))
                else:venue=tidy(addr)
                venue=venue+" "+tidy(locobj.get("name"))
            else:venue=tidy(locobj)
            loc=place(venue,source.get("city",""))
            r=row(n,d,loc,valid_url(x.get("url",""),url) or url,contact(root,url),url)
            if r:out.append(r)
    return out

def parse_tables(root,source,url):
    out=[]
    for table in root.xpath("//table"):
        rows=table.xpath(".//tr")
        if not rows:continue
        for i,tr in enumerate(rows[:5]):
            cols=tr.xpath("./th|./td")
            names=[normalized(text(c)) for c in cols]
            ni=next((j for j,v in enumerate(names) if v in ("conference name","name of conference","conference","event title","conference title")),None)
            di=next((j for j,v in enumerate(names) if v in ("date","dates","start date","conference date","conference dates","event dates")),None)
            if ni is None or di is None:continue
            li=next((j for j,v in enumerate(names) if v in ("venue","location","place")),None)
            ui=next((j for j,v in enumerate(names) if v in ("link","url","website","conference link","external url","details")),None)
            for rr in rows[i+1:]:
                cells=rr.xpath("./th|./td")
                if len(cells)<=max(ni,di):continue
                n=text(cells[ni])
                if not n or NOT_CONF.fullmatch(n):continue
                d=start_date(text(cells[di]))
                loc=place(text(cells[li]),source.get("city","")) if li is not None and li<len(cells) else ""
                if not loc and source.get("at_campus"):loc=source.get("city","")+", India" if source.get("city") else ""
                target=url
                title_anchors=cells[ni].xpath(".//a[@href]")
                if title_anchors:
                    target=valid_url(title_anchors[0].get("href"),url) or url
                if ui is not None and ui<len(cells):
                    anchors=cells[ui].xpath(".//a[@href]")
                    target=(valid_url(anchors[0].get("href"),url) if anchors else valid_url(text(cells[ui]),url)) or url
                r=row(n,d,loc,target,contact(rr,url),url)
                if r:out.append(r)
            break
    return out

def parse_cards(root,source,url):
    out=[]
    nodes=root.xpath("//h1|//h2|//h3|//h4")
    nodes.extend(root.xpath("//article//a[@href]|//li//a[@href]"))
    checked=set()
    for h in nodes:
        n=event_name(text(h))
        if not n:continue
        parents=[h.getparent(),h.getparent().getparent() if h.getparent() is not None else None]
        if h.tag=="a":
            # Include only a bounded article/list item, never a general page wrapper.
            containers=h.xpath("ancestor::*[self::article or self::li][1]")
            parents=containers
        for p in parents:
            if p is None or (p,n) in checked:continue
            checked.add((p,n))
            t=text(p)
            if len(t)>2900 or len(t)<len(n)+12:continue
            other={normalized(text(x)) for x in p.xpath(".//h1|.//h2|.//h3|.//h4"+("|.//a[@href]" if h.tag=="a" else "")) if event_name(text(x))}
            if any(v!=normalized(n) for v in other):continue
            d=event_date(p)
            if not d:
                parse_note("card_missing_event_date");continue
            mode=label_value(p,["Event Mode","Mode"])
            if "online" in mode.casefold() and not re.search(r"hybrid|offline|in.person",mode,re.I):continue
            loc=explicit_venue(p,source.get("city",""),fallback=source.get("at_campus",False))
            if not loc:
                parse_note("card_missing_indian_venue");continue
            target=valid_url(h.get("href"),url) if h.tag=="a" else best_link(p,url)
            r=row(n,d,loc,target or url,contact(p,url),url)
            if r:out.append(r);break
    return out

def single_event(root,source,url):
    out=[]
    n=source.get("title","") or next((event_name(text(h)) for h in root.xpath("//h1|//h2|//h3") if event_name(text(h))),"")
    if not n:
        title=root.xpath("string(//title)")
        n=event_name(title.split("|")[0])
    if not n:return []
    if source.get("title"):
        tokens=set(normalized(n).split())-{"international","national","conference","symposium","on","the","of","and","in","annual","congress"}
        page=normalized(text(root))
        if tokens and sum(bool(re.search(r"\b"+re.escape(k)+r"\b",page)) for k in tokens)/len(tokens)<0.65:return []
    if re.search(r"\b(?:conference|event|symposium) (?:has been |is )?(?:cancelled|canceled|postponed indefinitely)\b",text(root)[:3000],re.I):return []
    if source.get("kind")!="event" and not source.get("title") and urllib.parse.urlsplit(url).path in ("","/","/index.html"):return []
    # Do not interpret a conference-list page as one event.
    if not source.get("title") and len([h for h in root.xpath("//h1|//h2|//h3") if event_name(text(h))])>4:return []
    if re.search(r"\b(posts|news|announcements)\b",n,re.I):return []
    mode=label_value(root,["Event Mode","Mode"])
    if re.search(r"\bonline\b",mode,re.I) and not re.search(r"hybrid|offline",mode,re.I):return []
    date=event_date(root,direct=True)
    if source.get("kind")=="event":
        primary=labelled_event_date(lines(root))
        if primary:date=primary
        else:date=hero_date(root,source) or date
    if not date and source.get("kind")=="event":
        arr=lines(root)
        for i,v in enumerate(arr[:90]):
            if DEADLINE.search(v) or (i and DEADLINE.search(arr[i-1])):continue
            nearby=" ".join(arr[i:i+6])
            if source.get("city") and source["city"].casefold() in nearby.casefold() and ACADEMIC.search(nearby) and not DEADLINE.search(nearby):
                date=start_date(nearby)
                if date:break
    if not date:
        parse_note("detail_missing_event_date");return []
    loc=explicit_venue(root,source.get("city",""))
    if not loc and source.get("kind")=="event":
        # A curated event's city may be used only when the official page
        # actually mentions it alongside the institution / campus.
        txt=text(root); c=source.get("city","")
        if c and c.casefold() in txt.casefold() and (source.get("name","").casefold() in txt.casefold() or (academic_domain(url) and ACADEMIC.search(txt[:2500])) or explicit_host(txt,c)) and not re.search(r"online only|virtual only",txt[:1500],re.I):
            loc=c+", India"
    r=row(n,date,loc,url,contact(root,url,event_page=True),url)
    return [r] if r else []

def parse_institution_page(root,source,url):
    if source.get("kind")=="event" and source.get("title"):
        return single_event(root,source,url) or json_events(root,source,url)
    out=json_events(root,source,url)+parse_tables(root,source,url)+parse_cards(root,source,url)
    if not out:out.extend(single_event(root,source,url))
    return out

def score_link(u,t):
    p=urllib.parse.urlsplit(u).path
    if re.search(r"\.(?:pdf|jpg|png|docx?|xlsx?|zip|jpeg)(?:$|\?)",u,re.I):return -10
    if re.search(r"(?:/login|/register|/admission|/alumni|/jobs|/careers|/archive|/downloads|/faculty|/author)(?:/|$)",p,re.I):return -10
    if NON_EVENT_LINK.search(t) and not CONF.search(t):return -10
    score=0
    if re.search(r"\b(?:conferences?|symposi(?:um|a)|congress(?:es)?|call for papers|colloquia)\b",t,re.I):score+=5
    if re.search(r"conference|symposium|congress|cfp|call-for-paper",p,re.I):score+=5
    if re.search(r"upcoming|events|calendar|announcements|news|notice|seminars|workshops",t+" "+p,re.I):score+=2
    if re.search(r"\b(?:research|departments?|schools?|academics?|centres?|centers?)\b",t+" "+p,re.I):score+=2
    if re.search(r"conference|symposium|congress|cfp",t+" "+p,re.I) and re.search(r"department|school|research|centre|center",t+" "+p,re.I):score+=2
    if any(str(TODAY.year+i) in t+" "+p for i in range(3)):score+=3
    if re.search(r"(?:19|20)\d{2}",p) and not any(str(TODAY.year+i) in p for i in range(3)):score-=4
    if re.search(r"/events?/[^/]+",p,re.I):score+=4
    if re.search(r"/authors?/?$|important-dates|call-for-papers",p,re.I):score+=3
    return score

def sitemap_candidates(base,cfg):
    # Only robots-advertised public sitemaps of the same institution. Read
    # minimal event-related child sitemap(s); do not spider the entire site.
    p=urllib.parse.urlsplit(base);origin=f"{p.scheme}://{p.netloc}"
    with CACHE_LOCK:rp=ROBOTS.get(origin)
    maps=(rp.site_maps() or []) if rp else []
    pending=[valid_url(x,base) for x in maps] or [origin+"/sitemap.xml",origin+"/sitemap_index.xml"]
    seen=set();out=[]
    while pending and len(seen)<int(cfg.get("sitemap_limit",6)) and time.monotonic()<cfg.get("_source_deadline",float("inf")):
        u=pending.pop(0)
        if not u or u in seen or not same_institution(u,base):continue
        seen.add(u)
        try:
            raw,final=fetch(u,cfg)
            parser=etree.XMLParser(resolve_entities=False,no_network=True,recover=False)
            tree=etree.fromstring(raw,parser)
            for x in tree.xpath("//*[local-name()='loc']/text()"):
                v=valid_url(x,base)
                if not v or not same_institution(v,base):continue
                if re.search(r"\.xml(?:$|\?)",v,re.I):
                    pending.append(v)
                    pending.sort(key=lambda x: (not bool(re.search(r"event|conference|news|post",x,re.I)),x))
                    continue
                if re.search(r"conference|symposium|congress|call-for-paper|/events?/[^/]+|/research/|/departments?/|/news/[^/]+",v,re.I):
                    if score_link(v,"")>=2:out.append((v,score_link(v,"")+3))
        except Exception:continue
    return sorted(set(out),key=lambda x:x[1],reverse=True)[:int(cfg.get("sitemap_candidate_limit",180))]

def classify_fetch_error(ex):
    reason=str(ex).casefold()
    if "robots.txt" in reason or "robots" in reason:return "robots restriction or unavailable"
    if isinstance(ex,urllib.error.HTTPError):return f"HTTP {ex.code}"
    if "certificate" in reason or "ssl" in reason or "tls" in reason:return "TLS/certificate error"
    if "timed out" in reason or "timeout" in reason:return "timeout"
    if "getaddrinfo" in reason or "name resolution" in reason or "name or service not known" in reason or "nodename" in reason:return "DNS failure"
    if "non-public" in reason:return "non-public address rejected"
    if "connection refused" in reason or "connection reset" in reason:return "connection failure"
    if "too large" in reason:return "response too large"
    return type(ex).__name__

def crawl_institution(source,cfg):
    if source.get("scan_depth")=="broad":
        cfg={**cfg,"max_pages_per_institution":cfg.get("broad_pages_per_institution",12),
             "min_pages_per_institution":cfg.get("broad_min_pages",6),
             "sitemap_limit":cfg.get("broad_sitemap_limit",3),
             "sitemap_candidate_limit":60,
             "microsites_per_institution":1}
    cfg={**cfg,"_source_deadline":time.monotonic()+int(cfg.get("broad_source_seconds",100) if source.get("scan_depth")=="broad" else cfg.get("deep_source_seconds",240))}
    base=source["url"]; cap=8 if source["kind"]=="event" else int(cfg.get("max_pages_per_institution",30))
    failures=[]
    pending=[(base,100)];seen=set();out=[]; successes=0; external_seen=set()
    if source["kind"]!="event":
        origin=urllib.parse.urlunsplit((*urllib.parse.urlsplit(base)[:2],"/","",""))
        entry_paths=cfg.get("event_entry_paths",[])
        if source.get("scan_depth")=="broad":entry_paths=entry_paths[:6]
        pending.extend((urllib.parse.urljoin(origin,path), 4) for path in entry_paths)
    if source["kind"]=="event":
        pending.extend((valid_url(u,base),95) for u in source.get("related_pages",[]) if valid_url(u,base) and same_institution(u,base))
    while pending and len(seen)<cap and time.monotonic()<cfg["_source_deadline"]:
        if len(seen)>=int(cfg.get("min_pages_per_institution",15)) and not any(rank>=5 for _,rank in pending):break
        pending.sort(key=lambda x:x[1],reverse=True)
        u,score=pending.pop(0)
        if u in seen:continue
        seen.add(u)
        try:
            raw,final=fetch(u,cfg)
            # Never follow unrelated websites during institution discovery.
            if not same_institution(final,base):
                failures.append("redirect outside institution")
                continue
            successes+=1
            if is_document(final,raw):
                out.extend(parse_document(raw,source,final,cfg));continue
            root=parse_html(raw)
            if source.get("directory")=="AISHE 2022-23" and not academic_domain(final):
                # A legacy URL can be parked or re-registered. Require academic
                # context before using it as an institution event source.
                if not ACADEMIC.search(text(root)[:10000]):continue
            clean=html.fromstring(etree.tostring(root,method="html"))
            for node in clean.xpath("//header|//footer|//nav"):
                node.drop_tree()
            out.extend(parse_institution_page(clean,source,final))
            out.extend(json_events(root,source,final))
            if source.get("kind")!="event":
                out.extend(discover_campus_event(root,source,final))
                # Institution-published outbound event links may point to an
                # independent microsite. Require original title/date/venue confirmation.
                if len(external_seen)<int(cfg.get("microsites_per_institution",3)):
                    for target,label,a in links(root,final):
                        if len(external_seen)>=int(cfg.get("microsites_per_institution",3)) or time.monotonic()>=cfg["_source_deadline"]:break
                        if target in external_seen or same_institution(target,base):continue
                        n=event_name(label)
                        if not n or len(n)<24:continue
                        block=a.getparent()
                        if block is None or len(text(block))>2000:continue
                        d=event_date(block)
                        loc=explicit_venue(block,source.get("city",""))
                        if not d or not loc:continue
                        external_seen.add(target)
                        out.extend(verify_candidate(n,d,loc,source["name"],target,cfg,final))
            if source.get("kind") == "event" and not out:
                out.extend(discover_campus_event(root,source,final))
            if len(seen)<cap and source.get("kind")=="event":
                for link,label,a in links(root,final):
                    if same_institution(link,base) and link not in seen and link.startswith(base.rstrip("/")+"/") and re.search(r"authors?|important.dates|call.for.papers|about|brochure",link+" "+label,re.I):
                        pending.append((link,80))
            if len(seen)<cap and source.get("kind")!="event":
                for link,label,a in links(root,final):
                    if not same_institution(link,base) or link in seen:continue
                    rank=score_link(link,label)
                    if is_document(link) and re.search(r"conference|symposium|congress|cfp|brochure|poster",label+" "+link,re.I):
                        # Only conference-linked documents; do not OCR arbitrary images.
                        if re.search(r"conference|symposium|congress|cfp",label+" "+link,re.I) or (CONF.search(text(root)[:1200]) and re.search(r"brochure|poster",label,re.I)):rank=8
                    if rank>=2:pending.append((link,rank+3))
                if successes==1 and cfg.get("sitemap_discovery",True):
                    pending.extend(sitemap_candidates(final,cfg))
                # Bound huge navigation menus and repeated links.
                pending=list(dict((v[0],v) for v in sorted(pending,key=lambda x:x[1])).values())
                pending=sorted(pending,key=lambda x:x[1],reverse=True)[:max(12,cap*3)]
        except Exception as ex:
            reason=classify_fetch_error(ex)
            failures.append(reason)
            if u==base and source.get("kind")!="event" and quality_tools.retryable({"status":"failed","error":reason}):
                alt=quality_tools.alternate_home(base)
                if alt and alt not in seen and same_institution(alt,base):pending.insert(0,(alt,99))
            LOG.debug("%s: %s",u,ex)
    if not successes:
        from collections import Counter
        summary=", ".join(f"{kind} ({n})" for kind,n in Counter(failures).most_common(4))
        raise ValueError("No public pages retrieved: "+(summary or "no eligible pages within scan budget"))
    if source["kind"]=="event":
        for r in out:
            if source.get("title") and title_match(r["name"],source["title"]):
                r["external_url"]=base
    return out

def discover_campus_event(root,source,url):
    # Use explicit event-local campus evidence, not the registry headquarters.
    if not re.search(r"/events?/|conference|symposium|20\d{2}",urllib.parse.urlsplit(url).path,re.I):return []
    root=html.fromstring(etree.tostring(root,method="html"))
    for node in root.xpath("//header|//footer|//nav"):
        node.drop_tree()
    txt=text(root)
    n=next((event_name(text(h)) for h in root.xpath("//h1|//h2|//h3") if event_name(text(h))),"")
    if not n:return []
    city=""
    for line in lines(root):
        if re.search(r"venue|campus|school of|department of|organized by|organised by",line,re.I):
            loc=place(line)
            if loc:city=loc.split(",")[0];break
    if not city:
        for line in lines(root):
            if re.search(r"\b(?:university|institute|college|school of engineering)\b",line,re.I) and len(line)<240:
                loc=place(line)
                if loc:city=loc.split(",")[0];break
    if not city:return []
    return single_event(root,{**source,"kind":"event","title":n,"city":city},url)

def search_discovery(source,cfg):
    key=os.environ.get("BRAVE_SEARCH_API_KEY")
    if not key:return []
    query=source.get("query") or f'site:{domain_key(source["url"])} (conference OR symposium OR "call for papers") ({TODAY.year} OR {TODAY.year+1} OR {TODAY.year+2})'
    endpoint="https://api.search.brave.com/res/v1/web/search?"+urllib.parse.urlencode({"q":query,"count":10})
    req=urllib.request.Request(endpoint,headers={"Accept":"application/json","X-Subscription-Token":key})
    with OPENER.open(req,timeout=cfg.get("request_timeout_seconds",12)) as response:
        data=json.loads(response.read(2000000))
    rows=[]
    for hit in data.get("web",{}).get("results",[]):
        u=valid_url(hit.get("url",""))
        if not u:continue
        # Cross-campus searches are restricted to Indian academic domains.
        # An indexed snippet is never passed directly into the published data.
        broad=bool(source.get("query"))
        if broad and not academic_domain(u):continue
        if not broad and not same_institution(u,source["url"]):continue
        try:
            raw,final=fetch(u,cfg)
            if broad and not academic_domain(final):continue
            if not broad and not same_institution(final,source["url"]):continue
            context=source if not broad else {"kind":"institution","url":final,"name":domain_key(final),"city":""}
            if is_document(final,raw):
                rows.extend(parse_document(raw,context,final,cfg))
                continue
            root=parse_html(raw)
            rows.extend(parse_institution_page(root,context,final))
            rows.extend(discover_campus_event(root,context,final))
        except Exception as ex:LOG.debug("Search candidate %s: %s",u,ex)
    return rows

def build_search_targets(registry,state,cfg):
    if not os.environ.get("BRAVE_SEARCH_API_KEY"):return []
    budget=max(0,int(cfg.get("search_queries_per_run",60)))
    history=state.get("search_history",{})
    topics=cfg.get("search_discipline_queries",[])
    cross=min(budget,int(cfg.get("cross_campus_search_queries",12)),len(topics))
    offset=(TODAY.toordinal()*4+dt.datetime.now(INDIA_TZ).hour//6)*max(1,cross)%max(1,len(topics))
    rotated=(topics[offset:]+topics[:offset])[:cross]
    # Mix discovery intents without increasing the existing query budget.
    # Many university notices use an abstract/paper deadline instead of "call for papers".
    slot=TODAY.toordinal()*4+dt.datetime.now(INDIA_TZ).hour//6
    intents=(' "call for papers"',' "abstract submission"',' "paper submission deadline"',' "conference brochure"')
    queries=[{"url":"discipline:"+topic,"name":topic,"query":f'India university college {topic} conference{intents[(slot+i)%len(intents)]} ({TODAY.year} OR {TODAY.year+1})'} for i,topic in enumerate(rotated)]
    # Reserve queries for institutions that are more likely to host research.
    reports=state.get("institution_scan_report",{})
    # Reserve some search slots for recoverable failed campuses, prioritizing least recently queried.
    campus=sorted(registry.values(),key=lambda x:(history.get(x["url"],""),x.get("directory") not in ("UGC","ROR"),x["name"]))
    failed=[x for x in campus if quality_tools.retryable(reports.get(x["url"],{}))]
    retry=failed[:min(4,max(0,budget-cross))]
    campus=retry+[x for x in campus if x not in retry]
    return queries+campus[:budget-cross]

def read_json(path,default):
    try:return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):return default
def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8");temp.replace(path)

def import_directory(cfg,state):
    registry=state.setdefault("registry",{})
    path=ROOT / "institutions.csv"
    if not path.exists():return
    with path.open(encoding="utf-8-sig",newline="") as f:
        for x in csv.DictReader(f):
            name=tidy(x.get("Name"));city=tidy(x.get("City"));u=valid_url(x.get("Website",""))
            aishe=bool(re.fullmatch(r"C-\d+",tidy(x.get("AISHE_ID"))) and x.get("Directory")=="AISHE 2022-23")
            if not name or not city or not u or (not aishe and not plausible_host(name)):continue
            key=domain_key(u);old=registry.get(key,{})
            if aishe:
                # Older AISHE directory URLs are seeds, not proof of an event;
                # keep stronger existing UGC/ROR website/name and scan history.
                registry[key]={**old,"kind":"institution","url":old.get("url") or u,
                    "name":old.get("name") or name,"city":old.get("city") or city,
                    "state":tidy(x.get("State")),"aishe_id":tidy(x.get("AISHE_ID")),
                    "directory":old.get("directory") or "AISHE 2022-23",
                    "institution_type":old.get("institution_type") or "Other institution",
                    "last_scan":old.get("last_scan","")}
            else:
                registry[key]={**old,"kind":"institution","url":u,"name":name,"city":city,"last_scan":old.get("last_scan","")}
    LOG.info("Institution directory: %s total known sites",len(registry))

UGC_PUBLIC_DIRECTORY="https://www.ugc.gov.in/universitydetails/Getuniversity_details?unitypeID=0"

def ugc_records(data,state):
    registry=state.setdefault("registry",{})
    accepted=0
    for item in data.get("List",[]):
        # Public university list displays these fields; never persist unrelated
        # API fields, contact information, or internal identifiers.
        name=tidy(item.get("uni_name"));addr=tidy(item.get("address"));website=tidy(item.get("url"))
        if not name or not website:continue
        if not website.startswith(("http://","https://")) and "." in website:website="https://"+website
        u=valid_url(website)
        if not u:continue
        key=domain_key(u);old=registry.get(key,{})
        loc=place(addr)
        city=old.get("city","") or (loc.split(",")[0] if loc else "")
        registry[key]={**old,"kind":"institution","url":u,"name":name,"city":city,"last_scan":old.get("last_scan",""),"directory":"UGC","institution_type":hosts.UGC_TYPES.get(item.get("uni_type"),"Not classified"),"type_source":UGC_PUBLIC_DIRECTORY}
        accepted+=1
    return accepted

def ugc_institutions(cfg,state):
    if not cfg.get("ugc_enabled",True):return
    try:age=(TODAY-dt.date.fromisoformat(state.get("ugc_last_refresh",""))).days
    except ValueError:age=999
    if age<7 and state.get("ugc_type_schema")==1:return
    try:
        raw,_=fetch(UGC_PUBLIC_DIRECTORY,cfg);data=json.loads(raw)
        count=ugc_records(data,state)
        if not count:raise ValueError("No usable UGC institution website URLs")
        state["ugc_last_refresh"]=TODAY.isoformat();state["ugc_type_schema"]=1
        LOG.info("UGC: %s public university website records; registry total %s",count,len(state["registry"]))
    except Exception as ex:LOG.warning("UGC directory unavailable: %s",ex)

def ror_institutions(cfg,state):
    registry=state.setdefault("registry",{})
    cursor=state.setdefault("ror_cursor",{})
    if not cfg.get("ror_enabled",True):return registry
    for query in cfg.get("ror_queries",["University","College","Institute"])*int(cfg.get("ror_pages_per_query",3)):
        page=int(cursor.get(query,1))
        try:
            url="https://api.ror.org/v2/organizations?"+urllib.parse.urlencode({"query":query,"filter":"country.country_code:IN,types:education","page":page})
            raw,_=fetch(url,cfg,obey_robots=False);d=json.loads(raw)
            for item in d.get("items",[]):
                if "education" not in item.get("types",[]):continue
                locs=[x["geonames_details"] for x in item.get("locations",[]) if x.get("geonames_details",{}).get("country_code")=="IN"]
                if not locs:continue
                title=next((x["value"] for x in item.get("names",[]) if "ror_display" in x.get("types",[])),"")
                if not title:continue
                for link in item.get("links",[]):
                    if link.get("type")!="website":continue
                    u=valid_url(link.get("value",""))
                    if not u:continue
                    key=domain_key(u)
                    old=registry.get(key,{})
                    registry[key]=dict(old,kind="institution",url=u,name=old.get("name") or title,city=locs[0].get("name","") or old.get("city",""),last_scan=old.get("last_scan",""),directory=old.get("directory","ROR"))
                    break
            total=int(d.get("number_of_results",0))
            cursor[query]=page+1 if page*20<min(total,10000) and d.get("items") else 1
            LOG.info("ROR %s page %s: %s institutions known",query,page,len(registry))
        except Exception as ex:LOG.warning("ROR discovery %s: %s",query,ex)
    return registry

def academic_domain(url):
    h=hostname(url)
    return bool(re.search(r"\.(?:ac|edu)\.in$",h))

def is_document(url, raw=b""):
    return raw.startswith(b"%PDF") or bool(re.search(r"\.(?:pdf|jpe?g|png|webp|tiff?)(?:$|\?)",url,re.I))

def labelled_event_date(arr):
    """Prefer explicit event dates and distinguish date-before-label schedules."""
    for i,v in enumerate(arr):
        m=re.match(r"^(?:conference|event|symposium|convention)\s+(?:start\s+)?dates?\s*[:–-]?\s*(.*)$",v,re.I)
        if m:
            if m[1] and not DEADLINE.search(m[1]):
                d=start_date(m[1])
                if d:return d
            prev=start_date(arr[i-1]) if i else None
            nxt=start_date(arr[i+1]) if i+1<len(arr) else None
            if nxt and i+2<len(arr) and re.search(r"post.conference|field tour|excursion",arr[i+2],re.I) and prev:return prev
            if nxt and not DEADLINE.search(arr[i+1]):return nxt
            if prev and not DEADLINE.search(arr[i-1]):return prev
    for i,v in enumerate(arr):
        if not CONF.fullmatch(v):continue
        prev=start_date(arr[i-1]) if i else None
        nxt=start_date(arr[i+1]) if i+1<len(arr) else None
        # Date placed before label e.g. 27–29 Jan / Conference / 30–31 Jan / Post-conference tour.
        if prev and i+2<len(arr) and re.search(r"post.conference|field tour|excursion",arr[i+2],re.I):return prev
        if nxt and not DEADLINE.search(arr[i+1]) and not re.search(r"field tour|workshop|excursion",arr[i+1],re.I):return nxt
        if prev and not DEADLINE.search(arr[i-1]):return prev
    return None

def hero_date(root,source):
    arr=lines(root)[:130];city=source.get("city","").casefold()
    for i,v in enumerate(arr[:100]):
        if not v or DEADLINE.search(v) or (i and DEADLINE.search(arr[i-1])):continue
        if len(v)>220 or re.search(r"field tour|pre.conference|post.conference|workshop|excursion",v,re.I):continue
        d=start_date(v)
        if not d:continue
        context=" ".join(arr[max(0,i-5):i+6])
        if city and city in context.casefold() and (ACADEMIC.search(context) or source.get("name","").casefold() in context.casefold()):
            if CONF.search(context) or source.get("title"):return d
    return None

def explicit_host(txt,city=""):
    # The host must be described as a college/university, not merely as
    # an audience or a nearby institution. Used for off-campus domains.
    for m in re.finditer(r"\b(?:host(?:ed|ing)?\s+(?:by|at)|organi[sz](?:ed|ing)\s+by|venue\s*:|held\s+at|host campus\s*:?)\s*(.{3,180})",txt,re.I):
        v=m[1]
        if ACADEMIC.search(v) and (city.casefold() in v.casefold() if city else place(v)):return True
    return False

def doc_text(raw,url,cfg):
    """Extract text; Tesseract is optional and only used on conference documents."""
    if raw.startswith(b"%PDF"):
        try:
            reader=PdfReader(io.BytesIO(raw))
            pages=[p.extract_text() or "" for p in reader.pages[:min(10,int(cfg.get("pdf_text_pages",8)))]]
            txt="\n".join(pages)
            if len(tidy(txt))>=100 and re.search(r"conference|symposium|congress|submission|important dates",txt,re.I):return txt
        except Exception:txt=""
        # Scanned PDF, optional system tools; never execute document contents.
        if not cfg.get("ocr_enabled",True) or not shutil.which("pdftoppm") or not shutil.which("tesseract"):return txt
        try:
            with tempfile.TemporaryDirectory() as td:
                src=Path(td)/"brochure.pdf";src.write_bytes(raw)
                prefix=Path(td)/"page"
                subprocess.run(["pdftoppm","-f","1","-l","3","-r","160","-png",str(src),str(prefix)],check=True,timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                return txt+"\n"+"\n".join(ocr_image(p) for p in sorted(Path(td).glob("page-*.png")))
        except (OSError,subprocess.SubprocessError):return txt
    if not cfg.get("ocr_enabled",True) or not shutil.which("tesseract"):return ""
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"poster";p.write_bytes(raw);return ocr_image(p)

def ocr_image(path):
    return subprocess.run(["tesseract",str(path),"stdout","-l","eng"],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=45,check=True).stdout

def brochure_title(arr):
    for i,v in enumerate(arr[:70]):
        if not CONF.search(v) or DEADLINE.search(v) or len(v)>220:continue
        m=re.search(r"(?:\d+(?:st|nd|rd|th)\s+)?(?:international|national|global|annual|regional)\s+(?:research\s+)?(?:conference|symposium|congress|convention)\b.*",v,re.I)
        if not m:continue
        n=m[0]
        if n.casefold().endswith((" on"," of"," in")):
            for nxt in arr[i+1:i+4]:
                if start_date(nxt) or re.search(r"^(?:venue|date|mode|call for|organized|department|\d)",nxt,re.I):break
                if len(nxt)>130:break
                n+=" "+nxt
        if event_name(n) and len(n)>24:return tidy(n)
    return ""

def document_rows(txt,source,url):
    arr=[tidy(x) for x in txt.splitlines() if tidy(x)]
    if len(tidy(txt))<50:return []
    first=" ".join(arr[:35])
    if not (academic_domain(url) or source.get("trusted_host") or explicit_host(tidy(txt),source.get("city",""))):return []
    if not ACADEMIC.search(first) and not explicit_host(tidy(txt),source.get("city","")):return []
    n=source.get("title") or brochure_title(arr)
    if not event_name(n) and not source.get("title"):return []
    if source.get("expected_date"):
        t=normalized(txt);tokens=set(normalized(n).split())-{"international","national","conference","symposium","on","the","of","and","in"}
        # At least 70% of distinctive title tokens must appear on original brochure.
        if not tokens or sum(bool(re.search(r"\b"+re.escape(k)+r"\b",t)) for k in tokens)/len(tokens)<0.70:return []
    d=labelled_event_date(arr)
    # An isolated date in the poster title area, not a submission deadline.
    if not d:
        for i,v in enumerate(arr[:30]):
            if i and DEADLINE.search(arr[i-1]) or DEADLINE.search(v):continue
            x=start_date(v)
            if x and (re.search(MONTH,v,re.I) or re.match(r"^\d{1,2}[/.\-]",v)):
                if CONF.search(" ".join(arr[max(0,i-7):i+1])) or source.get("title"):
                    d=x;break
    loc=""
    city=source.get("city","")
    for i,v in enumerate(arr[:55]):
        if re.match(r"^(?:venue|location|host campus)\b",v,re.I):
            loc=place(" ".join(arr[i:i+3]),city)
            if loc:break
    if not loc and city and re.search(r"\b"+re.escape(city)+r"\b",first,re.I):loc=city+", India"
    if not loc:
        for v in arr[:30]:
            if len(v)<160 and (re.search(r"\bIndia\b",v,re.I) or ACADEMIC.search(v) or re.search(r"\b(?:Rajasthan|Gujarat|Tamil Nadu|Karnataka|Maharashtra|Kerala|Odisha|Delhi)\b",v,re.I)):
                loc=place(v)
                if loc:break
    if re.search(r"\b(?:online only|virtual only|fully online)\b",first,re.I):return []
    # A candidate directory date is only a cross-check; not a replacement for
    # a missing event date in the original brochure.
    if source.get("expected_date") and (not d or d.isoformat()!=source["expected_date"]):return []
    ct=""
    for mail in re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",txt):
        if re.search(r"conf|event|sympos|202[6789]|rssi|icgibs",mail.split("@")[0],re.I):ct=mail;break
    r=row(n,d,loc,url,ct,url)
    return [r] if r else []

def parse_document(raw,source,url,cfg):
    try:return document_rows(doc_text(raw,url,cfg),source,url)
    except Exception as ex:LOG.debug("Brochure %s: %s",url,ex);return []

def parse_ieee(source,cfg):
    b,u=fetch(source["url"],cfg);root=parse_html(b);out=[]
    for table in root.xpath("//table"):
        trs=table.xpath(".//tr")
        for i,tr in enumerate(trs[:5]):
            hdr=[normalized(text(x)) for x in tr.xpath("./td|./th")]
            ni=next((j for j,h in enumerate(hdr) if "conference title" in h or "conference name" in h),None)
            di=next((j for j,h in enumerate(hdr) if "conference date" in h or h=="dates"),None)
            oi=next((j for j,h in enumerate(hdr) if "organizer" in h or "organiser" in h or "venue" in h),None)
            if None in (ni,di,oi):continue
            for rr in trs[i+1:]:
                cells=rr.xpath("./td|./th")
                if len(cells)<=max(ni,di,oi):continue
                org=text(cells[oi])
                if not plausible_host(org):continue
                loc=place(org);d=start_date(text(cells[di]))
                strong=cells[ni].xpath(".//strong")
                n=event_name(text(strong[0]) if strong else re.split(r"IEEE Conference ID",text(cells[ni]),flags=re.I)[0])
                a=cells[ni].xpath(".//a[@href]")
                dest=valid_url(a[0].get("href"),u) if a else u
                r=row(n,d,loc,dest,"",u)
                if r:out.append(r)
            break
    return out

def title_match(a,b):
    a,b=normalized(a),normalized(b)
    return bool(a and b and (a==b or (min(len(a),len(b))>=24 and (a in b or b in a)) or difflib.SequenceMatcher(None,a,b).ratio()>=0.89))

def verify_candidate(name,date,loc,org,url,cfg,origin):
    """Directory data is NEVER sufficient alone. Check a matching original page."""
    if not url or not valid_url(url) or not date or not plausible_date(date):return []
    if re.search(r"forms\.gle|docs\.google\.com/forms|rzp\.io|cmt3\.research|easychair.org|/register(?:/|$)|/registration(?:/|$)",url,re.I):return []
    city=loc.split(",")[0]
    try:
        data,final=fetch(url,cfg)
        # For PDF outside an academic domain, need explicit host evidence.
        if is_document(final,data):
            s={"title":name,"city":city,"expected_date":date.isoformat(),"kind":"document"}
            rs=parse_document(data,s,final,cfg)
        else:
            root=parse_html(data)
            # Cannot blindly trust affiliate listings claiming an institution.
            txt=" ".join(lines(root))
            if re.search(r"\b(?:conference|event|symposium) (?:has been |is )?(?:cancelled|canceled|postponed indefinitely)\b",txt[:3000],re.I):return []
            mode=label_value(root,["Event Mode","Mode"])
            if re.search(r"\bonline\b",mode,re.I) and not re.search(r"hybrid|offline|in.person",mode,re.I):return []
            if not academic_domain(final) and not explicit_host(txt,city):return []
            # Require the original page to contain matching title or acronym.
            heads=[text(h) for h in root.xpath("//h1|//h2|//h3|//title")]
            if not any(title_match(name,h) for h in heads) and normalized(name) not in normalized(txt):
                parse_note("candidate_title_mismatch");return []
            source={"kind":"event","name":org,"city":city,"title":name}
            rs=single_event(root,source,final)
            if not rs:
                # Explicit title plus explicitly labelled date and campus.
                d=labelled_event_date(lines(root)) or event_date(root,direct=True)
                if d==date and (explicit_host(txt,city) or (academic_domain(final) and city.casefold() in txt.casefold() and ACADEMIC.search(txt))):
                    r=row(name,d,loc,final,contact(root,final,event_page=True),origin)
                    rs=[r] if r else []
        result=[]
        for r in rs:
            if r["start_date"]!=date.isoformat():parse_note("candidate_date_mismatch");continue
            if r["location"]!=loc:parse_note("candidate_venue_mismatch");continue
            result.append(r)
        return result
    except Exception as ex:LOG.debug("Candidate %s: %s",url,ex);return []

def parse_academic_connect(source,cfg):
    # Public GET endpoint used by the site's ordinary public Upcoming Events
    # interface. No authentication, user data or hidden admin endpoint.
    raw,origin=fetch(source["url"],cfg);data=json.loads(raw);out=[]
    if not data.get("ok"):raise ValueError("Academic Connect public list unavailable")
    for item in data.get("items",[]):
        if item.get("category","").casefold() not in ("conference","symposium"):continue
        if not re.search(r"offline|hybrid|physical|in.person",item.get("mode",""),re.I):continue
        n=tidy(item.get("title"));org=tidy(item.get("organizer"));d=start_date(item.get("start_date"))
        loc=place(org)
        if not plausible_host(org) or not loc or not d:continue
        candidates=[valid_url(item.get("brochure_url",""),origin),valid_url(item.get("register_url",""),origin)]
        for u in dict.fromkeys(candidates):
            if not u:continue
            rs=verify_candidate(n,d,loc,org,u,cfg,origin)
            if rs:out.extend(rs);break
    return out

def alert_candidates(root,origin):
    for tr in root.xpath("//tr[.//td[contains(@class,'conference-name')]]"):
        a=tr.xpath(".//td[contains(@class,'conference-name')]/a[@href]")
        if not a:continue
        u=valid_url(a[0].get("href"),origin)
        if not u or not same_institution(u,origin) or "/event/" not in u:continue
        yield u

def alert_event(root):
    for s in root.xpath("//script[@type='application/ld+json']"):
        try:d=json.loads(s.text or "")
        except ValueError:continue
        items=d.get("@graph",[d]) if isinstance(d,dict) else d
        for x in items:
            if x.get("@type")!="Event":continue
            org=x.get("organizer",{})
            if not isinstance(org,dict):continue
            link=valid_url(org.get("url",""))
            n=event_name(x.get("name",""));date=start_date(x.get("startDate",""))
            l=x.get("location",{});loc=place(tidy(l.get("name",""))) if isinstance(l,dict) else ""
            # No commercial event published merely because it uses an
            # academic-sounding title. Only candidates with an institution
            # name/domain or explicit campus-host claim deserve verification.
            if n and date and loc and link and (academic_domain(link) or plausible_host(org.get("name","")) or explicit_host(tidy(x.get("description","")),loc.split(",")[0])):
                return n,date,loc,org.get("name",""),link
    return None

def parse_alerts(source,cfg):
    raw,origin=fetch(source["url"],cfg);root=parse_html(raw)
    candidates=list(dict.fromkeys(alert_candidates(root,origin)))
    # A different public page each day, so the same 50 near-term listings
    # do not exhaust discovery. No hidden authentication or POST endpoint.
    page=int(cfg.get("alerts_page",1))
    if page>1:
        u=source["url"]+("&" if "?" in source["url"] else "?")+urllib.parse.urlencode({"page":page})
        try:
            b,f=fetch(u,cfg)
            other=list(dict.fromkeys(alert_candidates(parse_html(b),f)))
            if other:candidates=list(dict.fromkeys(other[:35]+candidates[:15]+other[35:]+candidates[15:]))
        except Exception as ex:LOG.warning("Conference Alerts page %s: %s",page,ex)
    if not candidates:raise ValueError("Public conference-alert listing structure changed")
    out=[]
    def inspect(u):
        try:
            data,final=fetch(u,cfg);x=alert_event(parse_html(data))
            return verify_candidate(*x,cfg,final) if x else []
        except Exception as ex:LOG.debug("Alert candidate %s: %s",u,ex);return []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for rs in pool.map(inspect,candidates[:int(cfg.get("alerts_detail_limit",50))]):out.extend(rs)
    return out


def process_source(s,cfg):
    kind=s["kind"]
    if kind=="infymeet":return parse_infymeet(s,cfg)
    if kind=="nptel":return parse_nptel(s,cfg)
    if kind=="ieee_section":return parse_ieee(s,cfg)
    if kind=="academic_connect":return parse_academic_connect(s,cfg)
    if kind=="alerts":return parse_alerts(s,cfg)
    if kind=="document":
        raw,final=fetch(s["url"],cfg)
        return parse_document(raw,s,final,cfg)
    return crawl_institution(s,cfg)

def deduplicate(rows,months=30):
    found={}
    for r in rows:
        d=start_date(r.get("start_date"))
        if not d or not TODAY<=d<=TODAY+dt.timedelta(days=int(months)*31):continue
        if not r.get("name") or non_event_title(r["name"]) or not r.get("location") or not valid_url(r.get("external_url","")):continue
        n=normalized(r["name"]); loc=normalized(r["location"])
        key=(n,d,loc)
        # Prefer direct event website to directory link; retain contact if present.
        prev=found.get(key)
        if prev:
            if hostname(prev["external_url"]) in ("infymeet.inflibnet.ac.in","nptel.ac.in","www.nptel.ac.in") and hostname(r["external_url"]) not in ("infymeet.inflibnet.ac.in","nptel.ac.in","www.nptel.ac.in"):
                newer=dict(r);newer["contact"]=r.get("contact") or prev.get("contact","");found[key]=newer
            elif not prev.get("contact") and r.get("contact"):prev["contact"]=r["contact"]
        else:found[key]=dict(r)
    # Shared calendar URLs can host multiple conferences on the same day.
    # Include title even when an older public row lacks its original source field.
    final={}
    for r in found.values():
        u=r["external_url"]
        k=(quality_tools.canonical_event_url(u),r["start_date"],normalized(r["name"]))
        old=final.get(k)
        if not old or len(r["name"])>len(old["name"]):
            if old and not r.get("contact"):r["contact"]=old.get("contact","")
            final[k]=r
    def same_title(p,r):
        a,b=normalized(p["name"]),normalized(r["name"])
        if quality_tools.canonical_event_url(p["external_url"])==quality_tools.canonical_event_url(r["external_url"]):
            # A common listing URL is not proof of identity. Only merge
            # title variants when the full title is present or tokens agree.
            return a==b or (min(len(a),len(b))>=24 and (a in b or b in a)) or set(a.split())==set(b.split())
        return title_match(p["name"],r["name"])
    merged=[]
    for r in sorted(final.values(),key=lambda r:(r["start_date"],r["name"].casefold())):
        prev=next((p for p in merged if p["start_date"]==r["start_date"] and normalized(p["location"])==normalized(r["location"]) and same_title(p,r)),None)
        if not prev:merged.append(r);continue
        # Prefer the direct original host/venue, then a more complete title.
        def quality(q):
            return (academic_domain(q["external_url"]), q["external_url"]!=q.get("source"), bool(q.get("contact")),len(q["name"]))
        if quality(r)>quality(prev):
            ct=prev.get("contact");prev.update(r)
            if not prev.get("contact"):prev["contact"]=ct or ""
        elif not prev.get("contact"):prev["contact"]=r.get("contact","")
    return merged

def enrich_contacts(rows,state,cfg):
    cache=state.setdefault("contact_cache",{})
    eligible=[]
    for r in rows:
        if r.get("contact"):continue
        url=r["external_url"]
        if is_document(url):continue
        if hostname(url) in ("infymeet.inflibnet.ac.in","nptel.ac.in","www.nptel.ac.in"):continue
        entry=cache.get(url)
        if entry:
            try:age=(TODAY-dt.date.fromisoformat(entry["checked"])).days
            except (KeyError,ValueError):age=99
            if age<=7:
                r["contact"]=entry.get("contact","")
                continue
        eligible.append(r)
    count=max(0,int(cfg.get("max_contact_pages_per_run",12)))
    def scan(r):
        url=r["external_url"]
        try:
            raw,final=fetch(url,cfg)
            doc=parse_html(raw)
            return contact(doc,final,event_page=True)
        except Exception:return ""
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for r,ct in zip(eligible[:count],pool.map(scan,eligible[:count])):
            r["contact"]=ct
            cache[r["external_url"]]={"checked":TODAY.isoformat(),"contact":ct}
    return rows

def public_rows(rows):
    items=[]
    for r in rows:
        item={k:r.get(k,"") for k in ("name","start_date","location","external_url","contact")}
        item.update({k:r.get(k,v) for k,v in pub.result([],"not_checked").items()})
        # Keep only safe, source-specific public evidence links.
        item["publication_claims"]=[c for c in item["publication_claims"] if valid_url(c.get("url",""))]
        item["details"]=r.get("details") or detail.empty_details(r)
        items.append(item)
    return items

def publish(rows,output,updated_at=None):
    output.mkdir(parents=True,exist_ok=True)
    timestamp=updated_at or dt.datetime.now(INDIA_TZ).isoformat(timespec="seconds")
    try: display_date=dt.datetime.fromisoformat(timestamp).astimezone(INDIA_TZ).strftime("%d %b %Y")
    except (ValueError,TypeError): display_date="Unknown"
    items=public_rows(rows)
    page=portal.render(items,display_date,TODAY)
    wb=Workbook();ws=wb.active;ws.title="Conferences";ws.sheet_view.showGridLines=False;ws.freeze_panes="B2";ws.append(HEADERS)
    widths=[62,37,26,17,21,31,33,23,17,35,45,40,56,37,43,29]
    def cell(i,j):return ws.cell(i,j if j==1 else j+2)
    for c in ws[1]:
        c.fill=PatternFill("solid",fgColor="184B61");c.font=Font(name="Calibri",size=11,bold=True,color="FFFFFF");c.alignment=Alignment(vertical="center",wrap_text=True)
    ws.row_dimensions[1].height=28
    cell(1,3).comment=Comment("The next relevant paper/abstract deadline. See the cell note for all official dates and conflicting evidence.","LWH Tracker")
    cell(1,8).comment=Comment("Organizer claims are not independent proof of future paper indexing. A source coverage match covers the named source only.","LWH Tracker")
    def add_note(i,col,claims):
        if not claims:return
        parts=[f'{x.get("value",x.get("category",""))} {x.get("kind",x.get("status",""))}\n{x.get("excerpt","")}\n{x.get("target",x.get("url",""))}' for x in claims]
        c=cell(i,col);c.comment=Comment("\n\n".join(parts),"Conference sources");c.comment.width=430;c.comment.height=min(500,80+65*len(parts))
    def link(i,col,url):
        if detail.browser_link(url):cell(i,col).hyperlink=url
    for i,r in enumerate(items,2):
        d=r["details"];status,group,deadline=detail.current_status(d,TODAY,dt.date.fromisoformat(r["start_date"]))
        fees=d.get("fees",[]);subs=d.get("submission_links",[]);instructions=d.get("instruction_links",[]);templates=d.get("template_links",[]);mode=d.get("mode")
        pubtext=portal.claim_text(r,"publication");idxtext=portal.claim_text(r,"indexing")
        if d.get("index_verification"):idxtext+="; named source coverage found (not edition verification)"
        elif any(x["category"] in pub.INDEXES for x in r["publication_claims"]):idxtext+="; not independently verified"
        ct=r["contact"] or "—"
        ws.append([r["name"],hosts.label(d),"; ".join(hosts.types(d)),dt.date.fromisoformat(r["start_date"]),dt.date.fromisoformat(deadline) if deadline else "Not stated",status,"; ".join(d["domains"]),r["location"],mode["value"] if mode else "Not stated",idxtext,pubtext,subs[0]["value"] if subs else instructions[0]["value"] if instructions else "Not found","; ".join(x["value"] for x in fees) or "Not found",templates[0]["value"] if templates else "Not found",r["external_url"],ct])
        for c in ws[i]:
            if isinstance(c.value,str):c.data_type="s"
            c.font=Font(name="Calibri",size=11,color="263442");c.alignment=Alignment(vertical="center",wrap_text=True)
            if i%2==0:c.fill=PatternFill("solid",fgColor="F2F6F8")
        for col in (2,3):cell(i,col).number_format="dd mmm yyyy"
        link(i,1,r["external_url"]);link(i,13,r["external_url"])
        if re.fullmatch(r"[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}",ct):cell(i,14).hyperlink="mailto:"+ct
        else:link(i,14,ct)
        date_claims=[]
        for x in list(d.get("deadlines",{}).values())+list(d.get("opening_dates",{}).values()):
            if x.get("conflict"):date_claims.extend(x.get("alternatives",[]))
            elif x.get("value"):date_claims.append(x)
        add_note(i,3,date_claims)
        if date_claims and deadline:
            x=next((x for x in date_claims if x["value"]==deadline),None)
            if x:link(i,3,x["url"])
        for kind,col in (("indexing",8),("publication",9)):
            cats=pub.INDEXES if kind=="indexing" else pub.ROUTES
            claims=[x for x in r["publication_claims"] if x["category"] in cats]
            if claims:
                link(i,col,claims[0]["url"]);add_note(i,col,claims+(d.get("index_verification",[]) if col==8 else []))
        if subs or instructions:link(i,10,(subs or instructions)[0]["target"]);add_note(i,10,subs+instructions)
        if fees:link(i,11,fees[0]["url"]);add_note(i,11,fees)
        if templates:link(i,12,templates[0]["target"]);add_note(i,12,templates)
        if mode:link(i,7,mode["url"]);add_note(i,7,[mode])
        for j in (1,3,7,8,9,10,11,12,13,14):
            if cell(i,j).hyperlink:cell(i,j).font=Font(name="Calibri",size=11,color="09607C",underline="single")
        h=hosts.hosts(d)
        if h:
            # Native link and evidence note alongside each hosting institution.
            ws.cell(i,2).hyperlink=h[0]["url"]
            ws.cell(i,2).font=Font(name="Calibri",size=11,color="09607C",underline="single")
            ws.cell(i,2).comment=Comment("\n\n".join(f'{x["value"]} — {x["role"]}\n{x["excerpt"]}\n{x["url"]}' for x in h),"Conference sources")
            typed=[x for x in h if x.get("type_source")]
            if typed:
                ws.cell(i,3).hyperlink=typed[0]["type_source"]
                ws.cell(i,3).font=Font(name="Calibri",size=11,color="09607C",underline="single")
        colors={"open":"246B41","today":"246B41","passed":"925137","past":"925137","conditional":"8B650B","upcoming":"8B650B","unknown":"687580"}
        cell(i,4).font=Font(name="Calibri",size=11,bold=True,color=colors.get(group,"687580"))
        lengths=[len(str(c.value or "")) for c in ws[i]]
        nlines=max(1,*[(l+int(w*.77)-1)//int(w*.77) for l,w in zip(lengths,widths)])
        ws.row_dimensions[i].height=max(29,min(175,16*nlines+8))
    for ch,w in zip("ABCDEFGHIJKLMNOP",widths):ws.column_dimensions[ch].width=w
    ws.auto_filter.ref=f"A1:P{ws.max_row}"
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        tmp=Path(tmp)
        (tmp/"index.html").write_text(page,encoding="utf-8")
        (tmp/"conferences.json").write_text(json.dumps({"updated_at":timestamp,"publication_note":"Organizer claims do not guarantee future indexing; source coverage matches are limited to named sources. Details are source-backed where available.","conferences":items},ensure_ascii=False,indent=2),encoding="utf-8")
        wb.save(tmp/"Conference_List.xlsx")
        for f in ("index.html","conferences.json","Conference_List.xlsx"):
            try:(tmp/f).replace(output/f)
            except PermissionError:
                if f=="Conference_List.xlsx":
                    p=output/("Conference_List_"+dt.datetime.now(INDIA_TZ).strftime("%Y%m%d_%H%M%S")+".xlsx");(tmp/f).replace(p)
                else:raise
    return len(items)

def configure_logging(state_dir):
    state_dir.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s",handlers=[logging.StreamHandler(sys.stdout),logging.FileHandler(state_dir/"run.log",encoding="utf-8")],force=True)

def select_institutions(registry,state,cfg):
    """Reserve deeper coverage for promising campuses even on the initial run."""
    limit=max(0,int(cfg.get("institutions_per_day",500)))
    reports=state.get("institution_scan_report",{})
    cached=state.get("source_cache",{})
    def days(value):
        try:return (TODAY-dt.date.fromisoformat(value)).days
        except (ValueError,TypeError):return 99999
    def known(s):
        return s.get("directory") in ("UGC","ROR")
    def productive(s):
        return bool(reports.get(s["url"],{}).get("count",0) or cached.get(s["url"],{}).get("rows"))
    def research(s):
        return bool(re.search(r"engineering|technology|medical|science|management|university|institute|research",s.get("name",""),re.I))
    def key(s):
        return (s.get("last_scan",""),not research(s),hashlib.sha256(domain_key(s["url"]).encode()).hexdigest())
    candidates=sorted(registry.values(),key=key)
    deep_limit=min(limit,int(cfg.get("productive_scan_budget",180)))
    # Deep scans have their own timestamp so a previously shallow-scanned
    # university is still eligible. Rotate universities instead of waiting
    # for all 33,000 records to receive their first scan.
    deep_candidates=[s for s in candidates if (productive(s) or known(s)) and
                     days(s.get("last_deep_scan",""))>=int(cfg.get("productive_revisit_days",3))]
    deep_candidates.sort(key=lambda s:(not productive(s),s.get("last_deep_scan",""),key(s)))
    deep=deep_candidates[:deep_limit]
    seen={domain_key(s["url"]) for s in deep}
    # Reserve an independent university/research-institution queue, then use
    # the rest of the daily budget on the broad oldest-first queue.
    priority_limit=min(max(0,limit-len(deep)),int(cfg.get("research_scan_budget",220)))
    priority=[s for s in candidates if domain_key(s["url"]) not in seen and known(s) and days(s.get("last_scan",""))>=1][:priority_limit]
    seen.update(domain_key(s["url"]) for s in priority)
    available=[s for s in candidates if domain_key(s["url"]) not in seen and days(s.get("last_scan",""))>=1]
    room=max(0,limit-len(deep)-len(priority))
    retry=[s for s in available if quality_tools.retryable(reports.get(s["url"],{})) and days(s.get("last_scan",""))>=3][:min(15,room)]
    broad=retry+[s for s in available if s not in retry][:room-len(retry)]
    for s in deep:s["scan_depth"]="deep"
    for s in priority+broad:s["scan_depth"]="broad"
    return deep+priority+broad

def collect(cfg,state_dir,output=None):
    configure_logging(state_dir)
    file=state_dir/"state.json"
    state=read_json(file,{"registry":{},"source_cache":{},"ror_cursor":{}})
    now=dt.datetime.now(INDIA_TZ)
    def checkpoint():
        atomic_json(file,state)
    import_directory(cfg,state)
    ugc_institutions(cfg,state)
    registry=ror_institutions(cfg,state)
    cfg["alerts_page"]=1+((TODAY.toordinal()*4+now.hour//6) % int(cfg.get("alerts_rotation_pages",24)))
    fixed_attempts=state.setdefault("fixed_attempts",{})
    def due(source):
        try:return (now-dt.datetime.fromisoformat(fixed_attempts[source["url"]])).total_seconds()>=int(cfg.get("alerts_refresh_hours",5) if source.get("kind")=="alerts" else cfg.get("curated_refresh_hours",20))*3600
        except (KeyError,ValueError,TypeError):return True
    fixed=[s for s in cfg.get("official_sources",[]) if due(s)]
    fixed_keys={s["url"] for s in fixed}
    selected=select_institutions(registry,state,cfg)
    sources=fixed+selected
    LOG.info("Scan queues: %s curated, %s deep, %s broad",len(fixed),sum(s.get("scan_depth")=="deep" for s in selected),sum(s.get("scan_depth")=="broad" for s in selected))
    scan_report=state.setdefault("institution_scan_report",{})
    search_history=state.setdefault("search_history",{})
    search_targets=build_search_targets(registry,state,cfg)
    cached=state.setdefault("source_cache",{})
    # Prioritized indexed discovery before costly rotating campus crawls.
    cfp_stats=cfp_queue.collect(state,cfg,sys.modules[__name__],checkpoint)
    organizer_stats=organizer_queue.collect(state,cfg,sys.modules[__name__],checkpoint)
    parser_stats=Counter()
    search_attempts=0;search_errors=0;success=0;results_count=cfp_stats["verified"]+organizer_stats["verified"];productive_sources=0;search_success=0
    for source in search_targets:
        try:
            search_attempts+=1
            rs=search_discovery(source,cfg)
            search_history[source["url"]]=now.isoformat()
            if rs:
                key="search:"+source["url"]
                cached[key]={"rows":deduplicate(rs+cached.get(key,{}).get("rows",[]),int(cfg.get("max_months_ahead",30))),"last_success":TODAY.isoformat()}
                results_count+=len(rs)
                search_success+=1
                checkpoint()
        except Exception as ex:
            search_errors+=1
            LOG.warning("Search discovery failed for %s: %s",source["name"],classify_fetch_error(ex))
            if isinstance(ex,urllib.error.HTTPError) and ex.code in (401,403,429):
                LOG.warning("Search API unavailable or rate-limited; direct public sources still processed.")
                break
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(16,max(1,int(cfg.get("workers",5))))) as pool:
        futures={pool.submit(process_source_report,s,cfg):s for s in sources}
        for completed, future in enumerate(concurrent.futures.as_completed(futures),1):
            s=futures[future];key=s["url"]
            try:
                rs,counts=future.result()
                parser_stats.update(counts)
                if rs:
                    cached[key]={"rows":deduplicate(rs+cached.get(key,{}).get("rows",[]),int(cfg.get("max_months_ahead",30))),"last_success":TODAY.isoformat()}
                else:
                    # A parser miss is not evidence of cancellation; preserve prior records.
                    # Empty parser results are ambiguous. Retain recent results
                    # until their event date or cache freshness limit expires.
                    LOG.info("%s: no confidently parsed future events",s["name"])
                scan_report[key]={"status":"scanned" if rs else "no events parsed","count":len(rs),"last_attempt":TODAY.isoformat(),"last_success":TODAY.isoformat(),"parser_attempts":counts}
                success+=1;results_count+=len(rs)
                productive_sources+=bool(rs)
                LOG.info("%s: %s upcoming conferences",s["name"],len(rs))
            except Exception as ex:
                LOG.warning("%s: %s",s["name"],ex)
                scan_report[key]={**scan_report.get(key,{}),"status":"failed; retry pending","last_attempt":TODAY.isoformat(),"error":str(ex),"parser_attempts":{}}
            finally:
                if s in selected:
                    s["last_scan"]=TODAY.isoformat()
                    if s.get("scan_depth")=="deep":s["last_deep_scan"]=TODAY.isoformat()
                if key in fixed_keys: fixed_attempts[key]=now.isoformat()
                if completed%40==0: checkpoint()
    with (state_dir/"institution_coverage.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f);writer.writerow(["Institution","Registry city","Website","Status","Raw events found","Last attempt","Last successful scan","Error","Directory","Last deep scan","Parser attempts (JSON)"])
        for source in sorted(registry.values(),key=lambda x:x["name"].casefold()):
            r=scan_report.get(source["url"],{})
            writer.writerow([source["name"],source.get("city",""),source["url"],r.get("status","pending"),r.get("count",""),r.get("last_attempt",""),r.get("last_success",""),r.get("error",""),source.get("directory",""),source.get("last_deep_scan",""),json.dumps(r.get("parser_attempts",{}),sort_keys=True)])
    # Refresh a bounded slice of submission/publication evidence while collecting,
    # not during the morning publish. Include prior published records as well.
    rows=merged_rows(cfg,state,output) if output is not None else merged_rows(cfg,state,None)
    if rows:
        enrich_contacts(rows,state,cfg)
        checkpoint()
        pub.enrich(rows,state,cfg,sys.modules[__name__])
        checkpoint()
        detail.enrich(rows,state,cfg,sys.modules[__name__])
        checkpoint()
    report={"collected_at":now.isoformat(),"completed_at":dt.datetime.now(INDIA_TZ).isoformat(),
        "registry_size":len(registry),"sources_attempted":len(sources),"sources_successful":success,
        "institutions_scanned":len(selected),"raw_rows_today":results_count,
        "search_api_enabled":bool(os.environ.get("BRAVE_SEARCH_API_KEY")),
        "search_attempts":search_attempts,"search_errors":search_errors,
        "productive_sources":productive_sources,"search_successful_with_events":search_success,
        "institutions_scanned_ever":sum(bool(scan_report.get(v["url"],{}).get("last_attempt")) for v in registry.values()),
        "priority_campuses_scanned":sum(s.get("scan_depth")=="deep" for s in selected),
        "aishe_seed_domains":sum(bool(s.get("aishe_id")) for s in registry.values()),
        "sources_returning_no_rows":success-productive_sources,"cfp":cfp_stats,"organizer_submissions":organizer_stats,
        "sources_failed":len(sources)-success,
        "parser_attempts":dict(parser_stats),
        "registry_unattempted":sum(not scan_report.get(v["url"],{}).get("last_attempt") for v in registry.values()),
        "registry_successfully_reached":sum(bool(scan_report.get(v["url"],{}).get("last_success")) for v in registry.values()),
        "merged_unique_upcoming":len(rows),
        "collection_note":"Parser attempts may overlap; no-event sources are not necessarily parsing failures."}
    state["last_collection"]=report
    if results_count:state["last_productive_collection"]=report["completed_at"]
    history=state.setdefault("collection_history",[])
    history.append(report)
    state["collection_history"]=history[-28:]
    checkpoint()
    atomic_json(state_dir/"collection.json",report)
    if not results_count:LOG.warning("No newly verified conferences in this batch; previous records retained.")
    return report

def merged_rows(cfg,state,output):
    combined=[]
    for entry in state.get("source_cache",{}).values():
        try:age=(TODAY-dt.date.fromisoformat(entry["last_success"])).days
        except (KeyError,ValueError):continue
        if age<=int(cfg.get("source_cache_days",180)):combined.extend(entry.get("rows",[]))
    previous=read_json(output/"conferences.json",{}).get("conferences",[]) if output is not None else []
    return deduplicate(combined+previous,int(cfg.get("max_months_ahead",30)))

def publish_collected(cfg,output,state_dir):
    configure_logging(state_dir)
    file=state_dir/"state.json"
    state=read_json(file,{})
    previous=read_json(output/"conferences.json",{}).get("conferences",[])
    report=state.get("last_collection",{})
    rows=merged_rows(cfg,state,output)
    if not rows:
        raise RuntimeError("No confidently verified future conferences. Existing public list left untouched.")
    # Publication is offline: apply only saved evidence, never crawl here.
    offline={**cfg,"max_contact_pages_per_run":0,"max_publication_events_per_run":0,"max_detail_events_per_run":0}
    enrich_contacts(rows,state,offline)
    pub.enrich(rows,state,offline,sys.modules[__name__])
    detail.enrich(rows,state,offline,sys.modules[__name__])
    old_by_url={(r.get("external_url"),r.get("start_date")):r for r in previous}
    for r in rows:
        old=old_by_url.get((r.get("external_url"),r.get("start_date")),{})
        if r.get("publication_check")!="checked" and old.get("publication_check")=="checked":
            for k in pub.result([],"not_checked"):
                if k in old:r[k]=old[k]
            r["publication_check"]="stale"
        if r.get("details",{}).get("detail_check")!="checked" and old.get("details",{}).get("detail_check")=="checked":r["details"]=dict(old["details"],detail_check="stale")
    atomic_json(file,state)
    count=publish(rows,output)
    open_count=sum(detail.current_status(r.get("details",{}),TODAY,start_date(r["start_date"]))[1] in ("open","today") for r in rows)
    quality={"institution_identified":sum(bool(hosts.hosts(r.get("details",{}))) for r in rows),
             "deadline_evidence":sum(any(v.get("value") and v.get("url") and not v.get("conflict") for v in r.get("details",{}).get("deadlines",{}).values()) for r in rows),
             "conflicting_deadlines":sum(any(v.get("conflict") for v in r.get("details",{}).get("deadlines",{}).values()) for r in rows),
             "publication_evidence":sum(bool(r.get("publication_claims")) for r in rows),
             "independent_index_source":sum(bool(r.get("details",{}).get("index_verification")) for r in rows)}
    atomic_json(state_dir/"coverage.json", {**report,"quality":quality,"updated_at":dt.datetime.now(INDIA_TZ).isoformat(),
        "last_productive_collection":state.get("last_productive_collection"),"published":count,"open_due":open_count,
        "previous_published":len(previous),"net_change":count-len(previous),
        "target":int(cfg.get("conference_target",500)),"target_reached":count>=int(cfg.get("conference_target",500))})
    LOG.info("Published %s upcoming conferences (%s confirmed open/due) to %s",count,open_count,output)
    return count

def run(cfg,output,state_dir):
    collect(cfg,state_dir,output)
    return publish_collected(cfg,output,state_dir)

def run_publications_only(cfg,output,state_dir):
    configure_logging(state_dir)
    file=state_dir/"state.json"
    state=read_json(file,{})
    rows=read_json(output/"conferences.json",{}).get("conferences",[])
    if not rows:raise RuntimeError("No existing conference list. Run the regular refresh first.")
    pub.enrich(rows,state,cfg,sys.modules[__name__],force=True)
    atomic_json(file,state)
    LOG.info("Updated publication classifications for %s conferences",publish(rows,output))

def run_details_only(cfg,output,state_dir):
    configure_logging(state_dir)
    file=state_dir/"state.json";state=read_json(file,{})
    snapshot=read_json(output/"conferences.json",{})
    rows=snapshot.get("conferences",[])
    if not rows:raise RuntimeError("No existing conference list. Run the regular refresh first.")
    ugc_institutions(cfg,state)
    detail.enrich(rows,state,cfg,sys.modules[__name__],force=True)
    atomic_json(file,state)
    # Discovery timestamp stays unchanged; details each have their own check date.
    count=publish(rows,output,updated_at=snapshot.get("updated_at"))
    LOG.info("Updated decision details for %s conferences.",count)

def rebuild_outputs(output):
    snapshot=read_json(output/"conferences.json",{})
    rows=snapshot.get("conferences",[])
    if not rows:raise RuntimeError("No existing conference list. Run the regular refresh first.")
    if not isinstance(snapshot.get("updated_at"),str):raise RuntimeError("Existing snapshot has no refresh timestamp.")
    count=publish(rows,output,updated_at=snapshot["updated_at"])
    print(f"Rebuilt HTML and Excel from {count} saved conferences. No source rescan.")

def schedule_windows():
    if os.name!="nt":raise RuntimeError("Use the cron instructions for Linux servers.")
    cmd=subprocess.list2cmdline([sys.executable,str(ROOT/"conference_tracker.py")])
    # Explicit opt-in; runs once per day at 06:00 local time on Windows.
    subprocess.run(["schtasks","/Create","/SC","DAILY","/ST","06:00","/TN","LWH India Conference Tracker","/TR",cmd,"/F"],check=True)
    print("Daily refresh installed for 06:00 local time. The PC must be powered on.")

def self_test():
    pub.self_test()
    assert start_date("27–28 February 2027")==dt.date(2027,2,27)
    assert start_date("February 27–28, 2027")==dt.date(2027,2,27)
    assert start_date("4th - 5th February 2027")==dt.date(2027,2,4)
    assert start_date("Jan 21, 2027 - Jan 22, 2027")==dt.date(2027,1,21)
    assert start_date("28 Jun 2027 to 29 Jun 2027")==dt.date(2027,6,28)
    assert place("University, Jaipur, Rajasthan")=="Jaipur, India"
    assert place("IIT Madras--Zanzibar")==""
    f=(TODAY+dt.timedelta(days=35)); dates=f.strftime("%d %B %Y")
    n=parse_html(f"<a href='https://fixture.test/conference'><h3>Fixture International Conference</h3><p>Institute: IIT Delhi</p><p>Venue: Delhi</p><p>Date: {dates}</p>More details</a>".encode())
    rows=parse_nptel_html(n,"https://nptel.ac.in/conferences")
    assert len(rows)==1 and rows[0]["location"]=="Delhi, India"
    inf=parse_html(f"<html><h1>Fixture College Conference</h1><div>Event Date</div><p>{dates}</p><div>Venue</div><p>Jaipur, Rajasthan</p><div>Organizer</div><p>Fixture College</p><a href='https://fixture.test/conf'>Visit Conference Website</a></html>".encode())
    r=infymeet_detail(inf,"https://infymeet.inflibnet.ac.in/event/demo/details")
    assert r and r["start_date"]==f.isoformat(),r
    o=parse_html(f"<div><h2>International Conference on Research</h2><p>Paper submission deadline: {dates}</p><p>Venue: Jaipur, India</p></div>".encode())
    assert event_date(o) is None
    rows.append(r)
    assert len(deduplicate(rows+rows))==2
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);publish(deduplicate(rows),p);w=load_workbook(p/"Conference_List.xlsx")
        assert w.sheetnames==["Conferences"] and [c.value for c in w.active[1]]==HEADERS
        assert w.active.max_column==16
        assert w.active.auto_filter.ref=="A1:P3"
        assert "<th>Publication</th>" not in (p/"index.html").read_text()
        assert "id=\"publication\"" in (p/"index.html").read_text()
        assert "id=\"institution\"" in (p/"index.html").read_text()
        assert len(json.loads((p/"conferences.json").read_text())["conferences"])==2
        assert "Organizer contact" in (p/"index.html").read_text()
    date=f.strftime("%d %B %Y")
    sample=f"Fixture Institute, Jaipur, India\nInternational Conference on Advanced Materials\nConference Dates\n{date}\nPaper Submission Deadline\n{(f-dt.timedelta(days=14)).strftime('%d %B %Y')}"
    ds=document_rows(sample,{"city":"Jaipur","title":"International Conference on Advanced Materials"},"https://fixture.ac.in/brochure.pdf")
    assert len(ds)==1 and ds[0]["start_date"]==f.isoformat()
    assert not document_rows(sample,{"city":"Jaipur","expected_date":f.isoformat(),"title":"International Conference on Unrelated Medical Genetics"},"https://fixture.ac.in/brochure.pdf")
    assert not document_rows(sample.replace("Conference Dates","Abstract Submission Deadline"),{"city":"Jaipur","title":"International Conference on Advanced Materials"},"https://fixture.ac.in/brochure.pdf")
    assert not document_rows(sample,{"city":"Jaipur","title":"International Conference on Advanced Materials"},"https://commercial.test/brochure.pdf")
    st={}
    assert ugc_records({"List":[{"uni_name":"Test University","address":"Jaipur, Rajasthan","url":"https://fixture.ac.in/","user_password":"dummy"}]},st)==1
    assert "user_password" not in str(st)
    assert labelled_event_date(["Early-bird registration deadline","27-29 January 2027","Conference","30-31 January 2027","Post-conference tour (optional)"])==dt.date(2027,1,27)
    assert labelled_event_date(["Submission Deadline","December 20, 2026","Conference","February 27–28, 2027","About"])==dt.date(2027,2,27)
    print("SELF-TEST PASSED: dates, deadline rejection, title/host verification, brochure parsing, India location, source parser, deduplication, XLSX/JSON/HTML.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",type=Path,default=ROOT/"output")
    p.add_argument("--state-dir",type=Path,default=ROOT/"state")
    p.add_argument("--config",type=Path,default=ROOT/"sources.json")
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--install-daily",action="store_true")
    p.add_argument("--deep",action="store_true",help="Expanded institution discovery and scan budget (slower)")
    p.add_argument("--quick",action="store_true",help="Refresh curated sources only; no ROR institution scan")
    p.add_argument("--publication-only",action="store_true",help="Classify the existing list without rediscovering events")
    p.add_argument("--details-only",action="store_true",help="Refresh submission details for saved conferences")
    p.add_argument("--format-only",action="store_true",help="Rebuild HTML/Excel using the saved JSON without crawling")
    phases=p.add_mutually_exclusive_group()
    phases.add_argument("--collect-only",action="store_true",help="Collect and checkpoint one batch without changing public files")
    phases.add_argument("--publish-only",action="store_true",help="Publish from saved state and prior snapshot without broad discovery")
    args=p.parse_args()
    if args.self_test:self_test();return
    if args.install_daily:schedule_windows();return
    cfg=json.loads(args.config.read_text(encoding="utf-8"))
    if args.quick:cfg["ror_enabled"]=False;cfg["ugc_enabled"]=False;cfg["institutions_per_day"]=0;cfg["alerts_detail_limit"]=15
    if args.deep:cfg["institutions_per_day"]=max(1250,int(cfg.get("institutions_per_day",0)));cfg["ror_pages_per_query"]=8;cfg["max_pages_per_institution"]=40;cfg["alerts_detail_limit"]=100;cfg["max_publication_events_per_run"]=300;cfg["max_detail_events_per_run"]=300
    state_dir=args.state_dir.resolve()
    state_dir.mkdir(parents=True,exist_ok=True)
    lock=state_dir/"run.lock"
    if lock.exists() and time.time()-lock.stat().st_mtime>24*3600:
        lock.unlink(missing_ok=True)
    try:
        fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        os.close(fd)
    except FileExistsError as ex:raise RuntimeError("A refresh is already running. Try again later.") from ex
    try:
        if args.format_only:rebuild_outputs(args.output_dir.resolve())
        elif args.details_only:run_details_only(cfg,args.output_dir.resolve(),state_dir)
        elif args.publication_only:run_publications_only(cfg,args.output_dir.resolve(),state_dir)
        elif args.collect_only:collect(cfg,state_dir,args.output_dir.resolve())
        elif args.publish_only:publish_collected(cfg,args.output_dir.resolve(),state_dir)
        else:run(cfg,args.output_dir.resolve(),state_dir)
    finally:
        lock.unlink(missing_ok=True)

if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:print("Cancelled.");sys.exit(2)
    except Exception as ex:print("ERROR:",ex,file=sys.stderr);sys.exit(1)
