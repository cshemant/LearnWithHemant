"""Deterministic offline regression tests for the V6 decision layer."""
import datetime as dt
import conference_details as d
import conference_tracker as c
import portal_view as view

TODAY=c.TODAY
future=TODAY+dt.timedelta(days=100)
event={"name":f"International Conference on Quantum Science and Technology (QST {future.year})","start_date":future.isoformat(),"location":"Jaipur, India","external_url":"https://fixture.test/qst"}
date=lambda days:(TODAY+dt.timedelta(days=days)).strftime("%d %B %Y")
def analyze(body,links=None):
    return d.analyze_pages(event,[{"url":event["external_url"],"text":event["name"]+"\n"+body,"links":links or []}],c,check_indexes=False)
def status(x):return d.current_status(x,TODAY,future)
a=analyze("Paper Submission Deadline: "+date(15)+"\nRegistration deadline: "+date(50)+"\nCamera-ready paper submission: "+date(65)+"\nHybrid mode\nRegistration Fees\nStudent\nINR 2,500",[("https://fixture.test/qst/template.docx","Paper Template"),("https://cmt3.research.microsoft.com/QST2030","Submit Paper"),("https://fixture.test/phd.doc","Thesis Template")])
assert a["deadlines"]["Paper"]["value"]==(TODAY+dt.timedelta(days=15)).isoformat(),a
assert status(a)[1]=="open" and a["mode"]["value"]=="Hybrid" and a["fees"],a
assert len(a["submission_links"])==1 and len(a["template_links"])==1
assert not analyze("Registration Fees\nBest Paper Awards\nRs. 0.5 Lacs")["fees"]
assert status(analyze("Paper submission deadline: "+date(-5)))[1]=="passed"
assert status(analyze("Abstract submission deadline: "+date(0)))[1]=="today"
assert status(analyze("Abstract Submission Opens: "+date(15)+"\nAbstract Submission Deadline: "+date(25)))[1]=="upcoming"
assert status(analyze("Abstract submission deadline: "+date(-5)+"\nFull paper submission deadline: "+date(15)))[1]=="conditional"
assert status(analyze("Abstract submission deadline: "+date(5)+"\nFull paper submission deadline: "+date(15)))[2]==(TODAY+dt.timedelta(days=5)).isoformat()
assert status(analyze("Paper submission deadline: "+date(5)+"\nPaper submission deadline: "+date(15)))[1]=="unknown"
assert status(analyze("Paper submission deadline: "+date(5)+"\nExtended paper submission deadline: "+date(15)))[2]==(TODAY+dt.timedelta(days=15)).isoformat()
assert status(analyze("Abstract Submission Opens: "+date(5)+" | Deadline: "+date(15)))[1]=="upcoming"
assert status(analyze("Registration deadline: "+date(15)+"\nCamera-ready paper submission: "+date(20)+"\nLast date for minisymposium proposal submission: "+date(10)))[1]=="unknown"
assert not d.browser_link("javascript:alert(1)") and not d.browser_link("http://127.0.0.1") and not d.browser_link("https://user:pass@example.com/")
assert d.official_index_candidate("https://www.scopus.com/sourceid/12345")=="Scopus"
assert not d.official_index_candidate("https://example.com/scopus.com/sourceid/12345")
assert not d.official_index_candidate("https://www.scopus.com/sources")
assert not analyze("Conference with Scopus logo; IEEE Xplore; Scopus.")["index_verification"]
print("V6 detail regression tests passed (dates, conflicts, future opening, abstract prerequisite, fees, modes, links, index scope).")
