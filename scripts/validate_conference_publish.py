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
