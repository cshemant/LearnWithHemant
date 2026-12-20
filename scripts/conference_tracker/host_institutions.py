"""Identify academic hosts from matching edition pages, never from sponsors or a venue alone."""
from __future__ import annotations
import re, urllib.parse, functools
import publication_tracker as pub

UGC_URL="https://www.ugc.gov.in/universitydetails/Getuniversity_details?unitypeID=0"
UGC_TYPES={"Private":"Private university","State":"Government university","Central":"Government university","Deemed to be Universities":"Deemed university"}
TYPES=("IIT","NIT","IIIT","IIM","Government university","Private university","Deemed university","Other institution","Not classified")
# Names and aliases, not event mappings. Ownership is taken from UGC records
# (or intrinsic institute designation), never inferred from an .ac.in domain.
ALIASES=[
 ("Poornima University","poornima.edu.in",["Poornima University"],""),
 ("Manipal University Jaipur","jaipur.manipal.edu",["Manipal University Jaipur"],""),
 ("KIIT Deemed to be University","kiit.ac.in",["KIIT Deemed to be University","KIIT University","Kalinga Institute of Industrial Technology (KIIT)","Kalinga Institute of Industrial Technology"],""),
 ("University of Calicut","uoc.ac.in",["University of Calicut","Calicut University"],""),
 ("University of Engineering & Management, Jaipur","jaipur.uem.edu.in",["University of Engineering and Management, Jaipur","University of Engineering & Management, Jaipur","University of Engineering & Management (UEM), Jaipur","University of Engineering and Management Jaipur","UEM Jaipur"],""),
 ("JK Lakshmipat University","jklu.edu.in",["JK Lakshmipat University"],""),
 ("Gyanmanjari Innovative University","gmiu.edu.in",["Gyanmanjari University","Gyanmanjari Innovative University"],""),
 ("Symbiosis International (Deemed University)","siu.edu.in",["Symbiosis International (Deemed University)","Symbiosis International University"],""),
 ("Vellore Institute of Technology","vit.ac.in",["Vellore Institute of Technology","VIT Vellore","VIT, Vellore"],""),
 ("Vardhaman College of Engineering","vardhaman.org",["Vardhaman College of Engineering"],"Other institution"),
 ("Rizvi College of Architecture","rizviarchitecture.edu.in",["Rizvi College of Architecture"],"Other institution"),
 ("Swami Keshvanand Institute of Technology, Management & Gramothan","skit.ac.in",["Swami Keshvanand Institute of Technology, Management & Gramothan","Swami Keshvanand Institute of Technology"],"Other institution"),
 ("Arya College of Engineering","aryacollege.org",["Arya College of Engineering"],"Other institution"),
 ("MITS School of Biotechnology","msb.ac.in",["MITS School of Biotechnology"],"Other institution"),
 ("Golaghat Engineering College","gecassam.ac.in",["Golaghat Engineering College"],"Other institution"),
 ("Federal Institute of Science and Technology","fisat.ac.in",["Federal Institute of Science and Technology"],"Other institution"),
 ("St. Joseph's College of Commerce","sjcc.edu.in",["St. Joseph's College of Commerce","St. Joseph’s College of Commerce"],"Other institution"),
 ("Jaipuria School of Business","jsb.jaipuria.edu.in",["Jaipuria School of Business"],"Other institution"),
 ("Santhiram Engineering College","srecnandyal.edu.in",["Santhiram Engineering College"],"Other institution"),
 ("Poornima Institute of Engineering & Technology","poornimainstitute.edu.in",["Poornima Institute of Engineering & Technology","Poornima Institute of Engineering and Technology"],"Other institution"),
 ("Lloyd Business School","lloydbusinessschool.edu.in",["Lloyd Business School"],"Other institution"),
 ("National Forensic Sciences University, Goa Campus","nfsu.ac.in",["National Forensic Sciences University, Goa Campus","NFSU Goa Campus"],""),
 ("National Institute of Pharmaceutical Education and Research, Ahmedabad","niperahm.ac.in",["National Institute of Pharmaceutical Education and Research (NIPER) - Ahmedabad","NIPER Ahmedabad","National Institute of Pharmaceutical Education and Research (NIPER), Ahmedabad"],"Other institution"),
]
for city,dom,alts in [
 ("Roorkee","iitr.ac.in",[]),("Madras","iitm.ac.in",["Chennai"]),("Delhi","iitd.ac.in",[]),("Bombay","iitb.ac.in",["Mumbai"]),("Kharagpur","iitkgp.ac.in",[]),("Guwahati","iitg.ac.in",[]),("Hyderabad","iith.ac.in",[]),("Kanpur","iitk.ac.in",[]),("BHU Varanasi","iitbhu.ac.in",["(BHU) Varanasi","(BHU)","BHU"]),("Ropar","iitrpr.ac.in",[]),("Indore","iiti.ac.in",[]),("Jodhpur","iitj.ac.in",[]),("Patna","iitp.ac.in",[]),("Gandhinagar","iitgn.ac.in",[]),("Mandi","iitmandi.ac.in",[]),("Dhanbad","iitism.ac.in",["(ISM) Dhanbad","(ISM), Dhanbad"]),("Bhubaneswar","iitbbs.ac.in",[]),("Palakkad","iitpkd.ac.in",[]),("Tirupati","iittp.ac.in",[]),("Goa","iitgoa.ac.in",[]),("Dharwad","iitdh.ac.in",[]),("Bhilai","iitbhilai.ac.in",[]),("Jammu","iitjammu.ac.in",[])]:
 ALIASES.append(("IIT "+city,dom,["IIT "+v for v in [city]+alts]+["Indian Institute of Technology "+v for v in [city]+alts]+["Indian Institute of Technology, "+v for v in [city]+alts],"IIT"))
for city,dom in [("Ahmedabad","iima.ac.in"),("Bangalore","iimb.ac.in"),("Calcutta","iimcal.ac.in"),("Indore","iimidr.ac.in"),("Lucknow","iiml.ac.in"),("Kozhikode","iimk.ac.in"),("Shillong","iimshillong.ac.in")]:
 ALIASES.append(("IIM "+city,dom,["IIM "+city,"Indian Institute of Management "+city,"Indian Institute of Management, "+city],"IIM"))
for city,dom in [("Rourkela","nitrkl.ac.in"),("Trichy","nitt.edu"),("Warangal","nitw.ac.in"),("Surathkal","nitk.ac.in"),("Silchar","nits.ac.in"),("Calicut","nitc.ac.in"),("Jaipur","mnit.ac.in")]:
 ALIASES.append(("NIT "+city,dom,["NIT "+city,"National Institute of Technology "+city,"National Institute of Technology, "+city],"NIT"))

def norm(s):
 return " ".join(re.findall(r"[a-z0-9]+",str(s).lower().replace("&"," and ").replace("’","'")))
def domain(url):
 return (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")
def same(a,b):
 return bool(a and b and (a==b or a.endswith("."+b) or b.endswith("."+a)))
def intrinsic(name):
 n=norm(name)
 if n.startswith(("indian institute of technology ","iit ")):return "IIT"
 if n.startswith(("national institute of technology ","nit ")):return "NIT"
 if n.startswith(("indian institute of information technology ","international institute of information technology ","indraprastha institute of information technology ","iiit ")):return "IIIT"
 if n.startswith(("indian institute of management ","iim ")):return "IIM"
 return ""
def directory(registry):
 # Use explicit academic directory names; no guessed expansions of arbitrary acronyms.
 data={}
 for key,r in registry.items():
  name=pub.clean(r.get("name",""));dom=domain(r.get("url",""))
  if not name or not dom or len(norm(name))<9:continue
  category=intrinsic(name) or r.get("institution_type") or ("Other institution" if re.search(r"\b(?:college|school)\b",name,re.I) else "Not classified")
  data[dom]={"name":name,"domain":dom,"aliases":[name],"type":category,"type_source":r.get("type_source","") if category not in ("IIT","NIT","IIIT","IIM") else ""}
 for name,dom,aliases,kind in ALIASES:
  old=data.get(dom,{})
  data[dom]={"name":name,"domain":dom,"aliases":aliases+old.get("aliases",[]),"type":kind or old.get("type","Not classified"),"type_source":old.get("type_source","") if not kind else ""}
 return list(data.values())

def build_matcher(registry):
 entries=directory(registry)
 mappings={}
 for ent in entries:
  for k in {norm(alias) for alias in ent["aliases"]}:
   if len(k)>=7:mappings.setdefault(k,[]).append(ent)
 # Token trie avoids a huge, slow regex when the official college directory
 # has tens of thousands of aliases. Leftmost, longest match semantics retained.
 trie={}
 for name in mappings:
  node=trie
  for token in name.split():node=node.setdefault(token,{})
  node[""]=name
 return trie,mappings

ROLE=re.compile(r"\b((?:jointly\s+)?organi[sz]ed\s+(?:annually\s+)?by|organi[sz]er(?:s)?(?:\s*[:–-]|$)|host(?:ed\s+(?:by|at)|\s+institution)|organi[sz]ing\s+(?:university|institution)|conducted\s+by)\b",re.I)
STOP=re.compile(r"\b(?:in\s+(?:association|collaboration|cooperation|partnership)\s+with|supported\s+by|sponsored\s+by|technical(?:ly)?\s+(?:co[- ]?)?sponsor|publisher|publication\s+partner|partner\s+universit|venue\b|speakers?\b|keynotes?\b|advisory\s+committee|registration\b|conference\s+dates?)",re.I)
REVERSE=re.compile(r"\b(?:is|are|will be|are jointly|is jointly)\s+organi[sz]ing\b|\b(?:proudly\s+)?(?:presents|announces)\s+(?:the|an|a)\s+(?:international|national|\w+\s+conference)",re.I)
def matches(s,matcher,official_domain):
 trie,mappings=matcher
 tokens=norm(s).split(); i=0
 while i<len(tokens):
  node=trie; j=i; matched=None; end=i
  while j<len(tokens) and tokens[j] in node:
   node=node[tokens[j]];j+=1
   if "" in node:matched=node[""];end=j
  if not matched:i+=1;continue
  i=end
  candidates=mappings[matched]
  compatible=[x for x in candidates if same(x["domain"],official_domain)]
  if len(compatible)==1:yield compatible[0]
  elif len(candidates)==1:yield candidates[0]

def literal_academic_host(text):
 # New colleges not listed in the directory may be extracted when the organizer
 # statement contains a short, self-contained, properly named academic entity.
 # Never infer ownership or expand abbreviations in this fallback.
 for value in reversed(re.split(r"[,|]",text)):
  value=pub.clean(value).strip(" .–-")
  value=re.sub(r"^(?:the\s+|and\s+|by\s+)", "",value,flags=re.I)
  value=re.sub(r"\s*\([A-Z0-9 -]{2,15}\)$","",value)
  if not 3<=len(value.split())<=12 or len(value)>125:continue
  if re.search(r"\b(?:department|faculty|centre|center|chair|committee|research scholars?|professor|conference|association|society|speaker|sponsor|partner|journal|publisher|hotel|campus|venue|university students|college students)\b",value,re.I):continue
  if not re.search(r"\b(?:college|university|institute|school)\b",value,re.I):continue
  if not re.match(r"^[A-Z]",value):continue
  if not re.fullmatch(r"[A-Za-z0-9&. ’'()/-]+",value):continue
  if re.fullmatch(r"(?:college|school|institute|university) of [a-z ]+",value,re.I):continue
  # Require every significant word to be title-case/uppercase (source typography).
  if any(w[0].islower() and w.lower() not in {"of","and","for","the","in","at","to"} for w in re.findall(r"[A-Za-z]+",value)):continue
  return {"name":value,"type":"Not classified" if "university" in norm(value).split() else "Other institution","type_source":"","domain":""}
 return None
def scan_hosts(event,pages,matcher):
 found={};literal_found=set()
 for p in pages:
  url=p["url"];dom=domain(url)
  lines=[pub.clean(x) for x in p["text"].splitlines() if pub.clean(x)]
  for i,line in enumerate(lines):
   if len(line)>1500:continue
   segments=[]
   for role in ROLE.finditer(line):
    before=line[:role.start()];after=line[role.end():].lstrip(" :–-·")
    # A menu link or generic heading is not an organizer statement.
    if re.search(r"\b(?:previous|past|last year|earlier edition|202[0-4])\b",before,re.I):continue
    if any(re.search(r"\b(?:previous editions?|past editions?|past conferences?|conference history)\b",v,re.I) for v in lines[max(0,i-2):i]):continue
    # Ignore unrelated conference links in a university event navigation menu.
    if re.search(r"(?:\d+(?:st|nd|rd|th)\s+|international\s+|national\s+|all india\s+)conference\s+(?:on|of)",before,re.I):
     if not pub.event_identity(event["name"],event["start_date"],before+" "+event["start_date"][:4]):continue
    if re.match(r"(?:in\s+association|in\s+collaboration|and\s+supported)",after,re.I):continue
    if not after or len(after)<100:
     for nxt in lines[i+1:i+4]:
      if ROLE.search(nxt) or len(nxt)>360:break
      cut=STOP.search(nxt)
      if cut:
       left=nxt[:cut.start()].strip()
       if left:after+=" "+left
       break
      if re.search(r"^(?:home|about|contact|menu|date|\d{1,2}\s|copyright|\d{4}$)",nxt,re.I):break
      # Allow a wrapped academic department or joint list, not unrelated paragraphs.
      if after and any(matches(after,matcher,dom)) and not re.match(r"^(?:and\b|&|\d+\.|,)",nxt,re.I):break
      after+=" "+nxt
    after=STOP.split(after,maxsplit=1)[0]
    after=re.split(r"(?<=[A-Za-z]{3})\.\s+(?=[A-Z])|;|\b(?:the conference|this conference)\b",after,maxsplit=1,flags=re.I)[0]
    segments.append((after,"Host" if "host" in role.group().lower() else "Organizer",line+" "+after))
   # Subject directly named before a contemporary organizing verb.
   rev=REVERSE.search(line)
   if rev:
    subject=line[:rev.start()]
    if len(subject.strip(" ,."))<8 and i:subject=lines[i-1]+" "+subject
    segments.append((subject,"Organizer",subject+" "+line[rev.start():]))
   # A matching official institutional event masthead can identify the listed
   # institution even when its hosting role is not explicit. Keep that distinct.
   if (i<10 or (i<65 and re.search(r"\b(?:department\s+of|school\s+of|about\s+the|about\s+IIT|at\s+(?:the\s+)?(?:VIT|IIT|IIM|NIT|IIIT)|platinum\s+jubilee)\b",line,re.I))) and len(line)<350 and not STOP.search(line):
    segments.append((line,"Event institution",line))
   for content,role,excerpt in segments:
    if not content:continue
    candidates=list(matches(content,matcher,dom))
    if not candidates and role!="Event institution":
     fallback=literal_academic_host(content)
     if fallback:candidates=[fallback];literal_found.add(fallback["name"])
    for ent in candidates:
     if role=="Event institution" and not same(dom,ent["domain"]):continue
     if re.fullmatch(r"(?:institute|school|college) of (?:engineering and technology|engineering|technology|management(?: studies)?|science(?: and technology)?)",norm(ent["name"])) and not same(dom,ent["domain"]):continue
     key=ent["name"];rank={"Host":3,"Organizer":2,"Event institution":1}
     item={"value":key,"type":ent["type"],"type_source":ent["type_source"],"role":role,"url":url,"excerpt":excerpt[:250]}
     if key not in found or rank[role]>rank[found[key]["role"]]:found[key]=item
 # An unlabelled masthead should not introduce an extra host when the same
 # edition already names its organizer(s).
 explicit=[x for x in found.values() if x["role"]!="Event institution"]
 named=[x for x in explicit if x["value"] not in literal_found]
 return sorted(named or explicit or list(found.values()),key=lambda x:(x["role"]!="Host",x["value"]))[:5]

def hosts(details):return details.get("hosting_institutions") or []
def types(details):return sorted({x["type"] for x in hosts(details)}) or ["Not classified"]
def label(details):
 h=hosts(details)
 if not h:return "Not stated"
 return "; ".join(x["value"]+(" (event institution)" if x["role"]=="Event institution" else "") for x in h)
