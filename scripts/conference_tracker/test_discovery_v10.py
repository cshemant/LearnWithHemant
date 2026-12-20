import unittest
from unittest.mock import patch
import conference_tracker as c
class Discovery(unittest.TestCase):
 def test_author_fallback(self):
  base='https://www.amrita.edu/events/icseams-2027/'
  title='International Conference on Sustainable Energy, Automation, Mechatronics, and Storage (ICSEAMS 2027)'
  source=dict(kind='event',url=base,name='Amrita Vishwa Vidyapeetham',city='Bengaluru',title=title,related_pages=[base+'authors/'])
  date=(c.TODAY+c.dt.timedelta(days=90)).strftime('%d %B %Y')
  def fetch(url,cfg):
   if url==base: raise ValueError('fixture unavailable')
   return f'<html><h1>{title}</h1><p>Conference Dates: {date}</p><p>Venue: Bengaluru, India</p></html>'.encode(),url
  with patch.object(c,'fetch',fetch):
   rows=c.crawl_institution(source,{})
  self.assertEqual(len(rows),1)
  self.assertEqual(rows[0]['location'],'Bengaluru, India')
 def test_slug(self):
  self.assertGreaterEqual(c.score_link('https://fixture.ac.in/events/icseams/',''),4)
if __name__=='__main__':unittest.main()
