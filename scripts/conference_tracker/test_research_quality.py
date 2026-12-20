"""Offline regression and generated-feed integrity checks."""
import datetime as dt
import json, os, sys
from pathlib import Path
from unittest.mock import patch
import conference_details as det
import conference_tracker as api
import research_quality as q

assert q.retryable({"status":"failed","error":"HTTP 503"})
assert not q.retryable({"status":"failed","error":"HTTP 429"})
assert not q.retryable({"status":"failed","error":"robots timeout"})
assert q.alternate_home("https://www.example.edu.in/events")=="https://example.edu.in/events"
assert q.canonical_event_url("https://example.edu.in/event/?utm_source=a&id=12#cfp")=="https://example.edu.in/event?id=12"
assert q.fee_amounts({"fees":[{"value":"Student INR 2,500"},{"value":"INR 100 to 300"},{"value":"₹200 discount"},{"value":"USD 5"}]})==[2500]
future=api.TODAY+dt.timedelta(days=100)
event={"name":f"International Conference on Quantum Science and Technology {future.year}","start_date":future.isoformat(),"location":"Jaipur, India","external_url":"https://fixture.test/qst"}
old=api.TODAY+dt.timedelta(days=5);new=old+dt.timedelta(days=10)
page={"url":event["external_url"],"text":event["name"]+"\nExtended paper submission deadline from "+old.strftime("%d %B %Y")+" to "+new.strftime("%d %B %Y"),"links":[]}
assert det.deadline_candidates(page,event,api)[0]["value"]==new.isoformat()
ieee="https://www.ieee.org/conferences/qst"
page["links"]=[(ieee,"IEEE official listing")]
with patch.object(api,"fetch",return_value=(("<html><h1>"+event["name"]+"</h1><p>"+future.strftime("%d %B %Y")+"</p></html>").encode(),ieee)):
    assert q.ieee_edition(event,[page],api,{})
with patch.object(api,"fetch",return_value=(b"<html><h1>IEEE Conferences</h1><p>2027</p></html>",ieee)):
    assert not q.ieee_edition(event,[page],api,{})
with patch.dict(os.environ,{"ELSEVIER_API_KEY":"test-only"}),patch.object(q,"serial_lookup",return_value={"source_name":"Journal of Quantum Science","url":"https://www.scopus.com/sourceid/123","scope":"metadata only"}):
    assert q.serial_matches([{"text":"Scopus Journal of Quantum Science ISSN 1234-5678","url":page["url"]}],api)
    assert not q.serial_matches([{"text":"Scopus unrelated Journal ISSN 1234-5678","url":page["url"]}],api)
print("Research quality regression checks passed")
if "--published" in sys.argv:
    p=Path(__file__).resolve().parents[2]/"research/conferences"
    data=json.loads((p/"conferences.json").read_text(encoding="utf-8"))["conferences"]
    feed=json.loads((p/"research-tools.json").read_text(encoding="utf-8"))
    assert len(feed["items"])==len(data)
    assert feed["as_of"]==api.TODAY.isoformat()
    assert len({r["id"] for r in feed["items"]})==len(data)
    for r in feed["items"]:
        assert (p/"event"/r["id"]/"index.html").is_file()
        assert isinstance(r["publication"],list) and isinstance(r["indexing"],list)
    assert (p/"tools"/"index.html").is_file() and (p/"tools"/"tools.js").is_file()
    assert '/research/conferences/tools/' in (p/"index.html").read_text(encoding="utf-8")
    print(f"Validated tools feed and {len(data)} event links")
