"""Offline regression checks for notifications, event identity and moderation imports."""
import datetime as dt
import os
import unittest
from unittest.mock import patch
import conference_tracker as c
import conference_details as d
import portal_view as p
import organizer_queue as q

class UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.future=c.TODAY+dt.timedelta(days=90)
        self.event={"name":"International Conference on Computing and Engineering","start_date":self.future.isoformat(),"location":"Jaipur, India","external_url":"https://fixture.test/conference"}
    def analyze(self,body):
        return d.analyze_pages(self.event,[{"url":self.event["external_url"],"text":self.event["name"]+"\n"+body,"links":[]}],c,check_indexes=False)
    def test_notification(self):
        deadline=(c.TODAY+dt.timedelta(days=10)).strftime("%d %B %Y")
        notice=(c.TODAY+dt.timedelta(days=20)).strftime("%d %B %Y")
        result=self.analyze("Paper submission deadline: "+deadline+"\nNotification of acceptance: "+notice)
        self.assertEqual(result["notification_date"]["value"],(c.TODAY+dt.timedelta(days=20)).isoformat())
        self.assertEqual(d.current_status(result,c.TODAY,self.future)[2],(c.TODAY+dt.timedelta(days=10)).isoformat())
        result=self.analyze("Acceptance notification: "+deadline+"\nNotification of acceptance: "+notice)
        self.assertTrue(result["notification_date"]["conflict"])
        self.assertEqual(d.current_status(result,c.TODAY,self.future)[1],"unknown")
    def test_slug(self):
        self.assertEqual(p.event_slug(self.event),p.event_slug(dict(self.event)))
        self.assertNotEqual(p.event_slug(self.event),p.event_slug({**self.event,"start_date":"2099-01-01"}))
    def test_disabled(self):
        with patch.dict(os.environ,{"CONFERENCE_EXPORT_TOKEN":""}):
            self.assertFalse(q.collect({}, {}, c, lambda:None)["enabled"])
    def test_moderation_not_verification(self):
        item={"id":"example","event_date":self.future.isoformat(),"name":self.event["name"],"city":"Jaipur","official_url":self.event["external_url"]}
        with patch.dict(os.environ,{"CONFERENCE_EXPORT_TOKEN":"x"*32}),patch.object(q,"get_approved",return_value=[item]),patch.object(c,"verify_candidate",return_value=[]):
            state={}
            report=q.collect(state,{},c,lambda:None)
            self.assertEqual(report["verified"],0)
            self.assertFalse(state.get("source_cache"))

if __name__=="__main__":unittest.main()
