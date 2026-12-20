"""Network-free tests for the staged discovery and publishing pipeline."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import conference_tracker as t
import cfp_queue as q

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.event_date=t.TODAY+dt.timedelta(days=80)
        self.name="International Conference on Verified Research and Engineering"
        self.site="https://university.ac.in/conference"
        self.row=t.row(self.name,self.event_date,"Jaipur, India",self.site)
        self.detail=b'<table><tr><td>Conference web page</td><td><a href="https://university.ac.in/conference">Official website</a></td></tr><tr><td>Submission link</td><td><a href="https://submission.test">Submit</a></td></tr></table>'
        self.listing=f'<table class="ct_table"><tr><td><a href="/cfp/sample">ICRE</a></td><td>{self.name}</td><td>Jaipur</td><td>{(t.TODAY+dt.timedelta(days=20)).isoformat()}</td><td>{self.event_date.isoformat()}</td><td>engineering</td></tr></table>'.encode()
        self.cfg=dict(cfp_enabled=True,cfp_verify_per_batch=1,institutions_per_day=0,official_sources=[],ror_enabled=False,ugc_enabled=False,max_detail_events_per_run=0,max_publication_events_per_run=0,max_contact_pages_per_run=0)
    def test_cfp_queue_persists_and_requires_verification(self):
        state={}
        def fetch(url,cfg):return (self.listing if url==q.URL else self.detail),url
        with patch.object(t,'fetch',side_effect=fetch),patch.object(t,'verify_candidate',return_value=[self.row]) as verify:
            r=q.collect(state,self.cfg,t,lambda:None)
            self.assertEqual(r['verified'],1)
            self.assertEqual(verify.call_args.args[4],self.site)
            self.assertEqual(q.collect(state,self.cfg,t,lambda:None)['attempted'],0)
            self.assertEqual(verify.call_count,1)
        with patch.object(t,'fetch',side_effect=fetch),patch.object(t,'verify_candidate',return_value=[]):
            state={}
            q.collect(state,self.cfg,t,lambda:None)
            self.assertFalse(state['source_cache'])
            self.assertEqual(q.collect(state,self.cfg,t,lambda:None)['attempted'],0)
    def test_offline_publication_merges_old_and_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd=Path(tmp)/"state";out=Path(tmp)/"output"
            old=t.row("National Conference on Applied Mathematics",self.event_date,"Delhi, India","https://college.ac.in/event")
            t.atomic_json(out/"conferences.json",{"conferences":[old]})
            t.atomic_json(sd/"state.json",{"source_cache":{"x":{"rows":[self.row,self.row],"last_success":t.TODAY.isoformat()}}})
            with patch.object(t,'fetch',side_effect=AssertionError("Network not permitted during publish")):
                self.assertEqual(t.publish_collected(self.cfg,out,sd),2)
            self.assertEqual(len(t.read_json(out/"conferences.json",{})['conferences']),2)
            self.assertEqual(t.read_json(sd/"coverage.json",{})["published"],2)
    def test_empty_collection_preserves_snapshot_and_saved_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            sd=Path(tmp)/"state";out=Path(tmp)/"output"
            t.atomic_json(out/"conferences.json",{"conferences":[self.row]})
            before=(out/"conferences.json").read_bytes()
            with patch.object(t,'import_directory'),patch.object(t,'fetch',side_effect=OSError("fixture unavailable")):
                report=t.collect(self.cfg,sd,out)
            self.assertEqual(report["raw_rows_today"],0)
            self.assertEqual((out/"conferences.json").read_bytes(),before)
            self.assertIsNone(t.read_json(sd/"state.json",{}).get("last_productive_collection"))
    def test_empty_snapshot_refuses_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                t.publish_collected(self.cfg,Path(tmp)/"output",Path(tmp)/"state")
    def test_list_not_official(self):
        self.assertEqual(len(list(q.listing(self.listing,t))),1)
        self.assertEqual(q.official_link(self.detail,t),self.site)
        self.assertEqual(q.official_link(b'<a href="https://fake.test">link</a>',t),"")
if __name__=='__main__':unittest.main()
