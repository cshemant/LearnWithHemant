from pathlib import Path
import json
from lxml import html
root = Path(__file__).resolve().parents[1]
p = root / 'research/conferences'
source = root / 'scripts/conference_tracker/output'
assert (p/'conferences.json').read_bytes() == (source/'conferences.json').read_bytes()
doc = html.parse(str(p/'index.html'))
rows = doc.xpath('//tr[contains(concat(" ",normalize-space(@class)," ")," conference ")]')
assert rows, 'No conference rows; refusing to publish'
assert len(doc.xpath('//thead//th')) == 6
assert len(doc.xpath('//*[@id="filter-toggle"]')) == 1
assert len(rows) == len(html.parse(str(source/'index.html')).xpath('//tr[contains(concat(" ",normalize-space(@class)," ")," conference ")]'))
for row in rows:
    for target in row.xpath('.//button[@aria-controls]/@aria-controls'):
        assert doc.xpath('//*[@id=$id]', id=target), target
print(f'Validated {len(rows)} conference rows and six columns')
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
assert len(doc.xpath('//*[@id="search" and not(ancestor::*[@id="filter-panel"])]')) == 1
assert len(doc.xpath('//button[@data-quick]')) == 4
assert doc.xpath('//*[@id="filter-panel"][@hidden]')
urls=ET.parse(p/'sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
assert len({v.text for v in urls})==len(urls)
event_urls=set()
for v in urls:
    url=v.text
    assert url.startswith('https://learnwithhemant.com/research/conferences/')
    path=root/urlsplit(url).path.strip('/')/'index.html'
    page=html.parse(str(path))
    assert page.xpath('//link[@rel="canonical"]/@href')==[url],url
    if '/event/' in url:event_urls.add(urlsplit(url).path)
    if '/browse/' in url:assert len(page.xpath('//tr[@class="conference"]'))>=3,url
assert len(event_urls)==len(rows),(len(event_urls),len(rows))
for row in rows:
    slug=row.get('data-event-slug')
    assert '/research/conferences/event/'+slug+'/' in event_urls
print(f'Validated {len(event_urls)} event pages and {len(urls)} sitemap entries')
