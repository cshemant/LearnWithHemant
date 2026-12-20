"""Offline regression tests: registry, scan rotation, noise titles, host matching."""
import datetime as dt
import json
import unittest
import conference_tracker as t
import host_institutions as h

class CoverageTests(unittest.TestCase):
    def test_registry_rotation_and_priority(self):
        state={}
        config=json.loads((t.ROOT/'sources.json').read_text())
        t.import_directory(config,state)
        registry=state['registry']
        self.assertGreaterEqual(len(registry),30000)
        self.assertTrue(all(x.get('aishe_id') for x in registry.values()))
        first=t.select_institutions(registry,state,config)
        self.assertEqual(len(first),config['institutions_per_day'])
        for item in first:item['last_scan']=t.TODAY.isoformat()
        second=t.select_institutions(registry,state,config)
        self.assertFalse({x['url'] for x in first}&{x['url'] for x in second})
        first[0]['last_scan']=(t.TODAY-dt.timedelta(days=4)).isoformat()
        state['source_cache']={first[0]['url']:{'rows':[{'name':'Fixture'}]}}
        third=t.select_institutions(registry,state,config)
        self.assertEqual(third[0]['url'],first[0]['url'])
        self.assertEqual(third[0]['scan_depth'],'deep')
        matcher=h.build_matcher(registry)
        self.assertTrue(list(h.matches('Organized by Poornima College of Engineering,Jaipur',matcher,'pce.poornima.org')))
    def test_heading_rejection(self):
        for title in ('Conference Awards','Conference Chair, Convener & Organizing Secretary(s)','Conference Committee','Conference Secretariat','The Conference','Theme Areas of the Conference','International Conference 2027','Conference Start Date :- 19/03/2027 Conference End Date:- 20/03/2027'):
            self.assertFalse(t.event_name(title))
            self.assertIsNone(t.row(title,t.TODAY+dt.timedelta(days=20),'Jaipur, India','https://example.org/event'))
        self.assertTrue(t.event_name('International Conference on Research Awards and Innovation'))
    def test_priority_queue_even_after_shallow_scan(self):
        state={'registry':{
            'research.example.org':{'url':'https://research.example.org/','name':'Research University','directory':'UGC','last_scan':t.TODAY.isoformat()},
            'other.example.org':{'url':'https://other.example.org/','name':'Other College','directory':'AISHE 2022-23','last_scan':''}}}
        cfg={'institutions_per_day':2,'productive_scan_budget':1,'research_scan_budget':1}
        selected=t.select_institutions(state['registry'],state,cfg)
        self.assertEqual(selected[0]['name'],'Research University')
        self.assertEqual(selected[0]['scan_depth'],'deep')
        self.assertEqual(len({s['url'] for s in selected}),2)
        selected[0]['last_deep_scan']=t.TODAY.isoformat()
        self.assertNotIn('Research University',[s['name'] for s in t.select_institutions(state['registry'],state,cfg)])
    def test_direct_title_link(self):
        root=t.parse_html(b'<article><h2><a href="/conf2027">International Conference on Robotics and AI</a></h2><p>Details</p></article>')
        self.assertEqual(t.best_link(root,'https://test.ac.in/events/'),'https://test.ac.in/conf2027')
    def test_search_budget_and_disabled_default(self):
        from unittest.mock import patch
        registry={'test.ac.in':{'url':'https://test.ac.in/','name':'University','directory':'UGC'}}
        cfg={'search_queries_per_run':2,'cross_campus_search_queries':1,'search_discipline_queries':['engineering']}
        with patch.dict('os.environ',{'BRAVE_SEARCH_API_KEY':''}):
            self.assertEqual(t.build_search_targets(registry,{},cfg),[])
        with patch.dict('os.environ',{'BRAVE_SEARCH_API_KEY':'fixture-only'}):
            selected=t.build_search_targets(registry,{},cfg)
            self.assertEqual(len(selected),2)
            self.assertIn('call for papers',selected[0]['query'])
            self.assertEqual(selected[1]['url'],'https://test.ac.in/')
    def test_fetch_error_labels(self):
        from urllib.error import HTTPError
        self.assertEqual(t.classify_fetch_error(HTTPError('https://test.ac.in',404,'not found',{},None)),'HTTP 404')
        self.assertEqual(t.classify_fetch_error(ValueError('robots.txt disallows fetching')),'robots restriction or unavailable')
        self.assertEqual(t.classify_fetch_error(TimeoutError('timed out')),'timeout')
    def test_department_link_discovery(self):
        self.assertGreaterEqual(t.score_link('https://college.ac.in/departments/computer-science','Computer Science Department'),2)

if __name__=='__main__':unittest.main()
