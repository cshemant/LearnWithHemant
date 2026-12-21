"""Offline regression tests for confirmed discovery defects; no network calls."""
import datetime as dt
import unittest
from unittest.mock import patch
import conference_tracker as c
D=c.TODAY+dt.timedelta(days=90)
ISO=D.isoformat()
NAME="International Conference on Applied Robotics and Intelligent Manufacturing"
ROOT="https://fixture.ac.in/events/"
SOURCE={"kind":"institution","city":"Jaipur","name":"Fixture University"}

class Tests(unittest.TestCase):
 def test_iso_structured_datetime(self):
    self.assertEqual(c.start_date(ISO+"T09:30:00+05:30"),D)
    html=c.parse_html(('<script type="application/ld+json">'+'{"@type":"Event","name":"'+NAME+'","startDate":"'+ISO+'T09:30:00+05:30","location":{"address":{"addressLocality":"Jaipur","addressCountry":"IN"}}}</script>').encode())
    self.assertEqual(c.json_events(html,SOURCE,ROOT)[0]["start_date"],ISO)
 def test_same_calendar_same_day_distinct_events(self):
    x=c.row(NAME,D,"Jaipur, India",ROOT,source=ROOT)
    y=c.row("International Symposium on Quantum Materials",D,"Jaipur, India",ROOT,source=ROOT)
    self.assertEqual(len(c.deduplicate([x,y,x.copy()])),2)
    # Prior published JSON intentionally omits the source field.
    x.pop("source");y.pop("source")
    self.assertEqual(len(c.deduplicate([x,y])),2)
    a=c.row("International Conference on Applied Robotics and Intelligent Manufacturing",D,"Jaipur, India",ROOT,source=ROOT)
    b=c.row("International Conference on Applied Robotics and Intelligent Materials",D,"Jaipur, India",ROOT,source=ROOT)
    self.assertEqual(len(c.deduplicate([a,b])),2)
 def test_anchor_only_event_card(self):
    html=c.parse_html(f'<article><a href="/robotics">{NAME}</a><time itemprop="startDate" datetime="{ISO}T09:00"></time><p>Venue: Jaipur, India</p></article>'.encode())
    rows=c.parse_cards(html,SOURCE,ROOT)
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]["external_url"],"https://fixture.ac.in/robotics")
 def test_unlabelled_post_date_not_event_date(self):
    html=c.parse_html(f'<article><a href="/robotics">{NAME}</a><time datetime="{ISO}"></time><p>Venue: Jaipur, India</p></article>'.encode())
    self.assertFalse(c.parse_cards(html,SOURCE,ROOT))
 def test_submission_date_not_event_date(self):
    html=c.parse_html(f'<article><a href="/robotics">{NAME}</a><p>Paper submission deadline: {ISO}</p><p>Venue: Jaipur, India</p></article>'.encode())
    self.assertFalse(c.parse_cards(html,SOURCE,ROOT))
 def test_parser_attempt_diagnostics(self):
    def fake(source,cfg):
       c.row(NAME,None,"Jaipur, India",ROOT)
       c.row(NAME,D,"",ROOT)
       return [c.row(NAME,D,"Jaipur, India",ROOT)]
    with patch.object(c,"process_source",fake):
       rows,stats=c.process_source_report(SOURCE,{})
    self.assertEqual(len(rows),1)
    self.assertEqual(stats,{"missing_event_date":1,"missing_indian_venue":1,"accepted_row":1})
 def test_plural_discovery(self):
    self.assertGreaterEqual(c.score_link("https://fixture.ac.in/notice","Conferences"),5)
if __name__=="__main__":unittest.main()
