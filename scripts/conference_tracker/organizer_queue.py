"""Optional authenticated moderation export; approval alone never publishes an event."""
import datetime as dt
import json
import os
import urllib.request
import logging
LOG=logging.getLogger("conference_tracker")
URL="https://learnwithhemant.com/api/conference-submissions?mode=approved"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def get_approved(token):
    req=urllib.request.Request(URL,headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:
        if response.status!=200:raise ValueError("Moderation service not ready")
        raw=response.read(1000001)
        if len(raw)>1000000:raise ValueError("Export exceeded limit")
    return json.loads(raw)["items"]

def collect(state,cfg,api,checkpoint):
    token=os.environ.get("CONFERENCE_EXPORT_TOKEN","")
    stats={"enabled":bool(token),"listed":0,"attempted":0,"verified":0,"errors":0}
    if not token:return stats
    queue=state.setdefault("organizer_queue",{})
    now=dt.datetime.now(api.INDIA_TZ)
    try:
        approved=get_approved(token)
        if not isinstance(approved,list):raise ValueError("Invalid export")
        stats["listed"]=len(approved)
    except Exception:
        # Never log credentials or the authenticated response body.
        LOG.warning("Organizer export unavailable; other discovery sources continue.")
        stats["errors"]+=1;return stats
    for item in approved:
        if not isinstance(item,dict) or not isinstance(item.get("id"),str):continue
        key=item["id"]
        previous=queue.get(key,{})
        if previous.get("next_attempt","")>now.isoformat():continue
        try:
            d=dt.date.fromisoformat(item["event_date"])
            name=api.event_name(item["name"]);site=api.valid_url(item["official_url"])
            city=api.tidy(item["city"])
            loc=api.place(city) or (city+", India" if city and not api.FOREIGN.search(city) and not api.re.search(r"online|virtual|tba",city,api.re.I) else "")
            if not(name and site and loc and api.plausible_date(d)):continue
        except (KeyError,TypeError,ValueError):continue
        if stats["attempted"]>=int(cfg.get("organizer_verify_per_batch",20)):break
        stats["attempted"]+=1
        verified=api.verify_candidate(name,d,loc,"",site,cfg,"organizer_moderated")
        if verified:
            state.setdefault("source_cache",{})["organizer:"+key]={"rows":verified,"last_success":api.TODAY.isoformat()}
            stats["verified"]+=len(verified);delay=168
        else:
            stats["errors"]+=1;delay=24
        queue[key]={"next_attempt":(now+dt.timedelta(hours=delay)).isoformat(),"event_date":d.isoformat()}
        checkpoint()
    for k in list(queue):
        if queue[k].get("event_date","")<api.TODAY.isoformat():del queue[k]
    checkpoint()
    return stats
