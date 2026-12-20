import datetime as dt
import host_institutions as h
import conference_details as detail
import conference_tracker as c

state={}
c.ugc_records({"List":[{"uni_name":"Example Academic University","url":"https://example.ac.in/","address":"Jaipur","uni_type":"Private"},{"uni_name":"Example State University","url":"https://state.ac.in/","address":"Jaipur","uni_type":"State"}]},state)
m=h.build_matcher(state["registry"])
assert h.UGC_TYPES["Central"]=="Government university"
today=c.TODAY
event={"name":f"International Conference on Quantum Science and Technology {today.year+1}","start_date":dt.date(today.year+1,5,15).isoformat(),"external_url":"https://event.example.ac.in/quantum","location":"Jaipur, India"}
def scan(text,url="https://example.ac.in/quantum"):
 return h.scan_hosts(event,[{"url":url,"text":event["name"]+"\n"+text}],m)
r=scan("Organized by\nDepartment of Science\nExample Academic University\nIn association with IIT Delhi\nSponsored by IIT Bombay")
assert len(r)==1 and r[0]["value"]=="Example Academic University" and r[0]["type"]=="Private university" and r[0]["role"]=="Organizer",r
assert not scan("Venue: IIT Delhi\nSponsored by IIT Bombay\nTechnical partner: IIT Roorkee\nSpeaker: Example State University","https://offsite.test/event")
r=scan("Jointly organised by IIT Delhi and Example State University","https://offsite.test/event")
assert {x["type"] for x in r}=={"IIT","Government university"},r
r=scan("Hosted by\nPoornima University\nIn collaboration with IIT Delhi","https://offsite.test/event")
assert len(r)==1 and r[0]["value"]=="Poornima University" and r[0]["role"]=="Host",r
r=scan("Example Academic University")
assert r and r[0]["role"]=="Event institution",r
assert not scan("Example Academic University","https://offsite.test/event")
r=detail.analyze_pages(event,[{"url":event["external_url"],"text":"Past edition 2001; hosted by IIT Delhi","links":[]}],c,{"_host_matcher":m},check_indexes=False)
assert not r["hosting_institutions"],r
r=scan("Hosted by the Institute of Engineering & Technology (IET), JK Lakshmipat University, Jaipur.","https://sankalp.jklu.edu.in")
assert len(r)==1 and r[0]["value"]=="JK Lakshmipat University",r
assert scan("Organized by Sunrise College of Engineering","https://offsite.test/event")[0]["value"]=="Sunrise College of Engineering"
assert h.types({"hosting_institutions":[]})==["Not classified"]
print("V7 host tests passed: roles, multiple organizers, sponsor/venue rejection, UGC classification, alias matching, unknowns, event identity.")
