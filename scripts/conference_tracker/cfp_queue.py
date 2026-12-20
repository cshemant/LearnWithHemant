"""Persistent, bounded discovery of organizer-posted CFPs. Directory links
are candidates only; the original event site must independently verify them."""
import datetime as dt
import logging
from urllib.parse import urlsplit

URL = "https://easychair.org/cfp/country?cc=in"
LOG = logging.getLogger("conference_tracker")


def listing(raw, api):
    root = api.parse_html(raw)
    for row in root.xpath('//table[contains(@class,"ct_table")]//tr'):
        cells = row.xpath('./td')
        if len(cells) != 6:
            continue
        links = cells[0].xpath('./a[@href]')
        if not links:
            continue
        url = api.valid_url(links[0].get('href'), URL)
        if api.hostname(url) != 'easychair.org' or not urlsplit(url).path.startswith('/cfp/') or urlsplit(url).query:
            continue
        name = api.event_name(api.text(cells[1]))
        city_text = api.text(cells[2])
        date = api.start_date(api.text(cells[4]))
        loc = api.place(city_text)
        if not loc and city_text and len(city_text) < 80 and not api.FOREIGN.search(city_text) and not api.re.search(r'virtual|online|tba|hybrid',city_text,api.re.I):
            loc = city_text.split(',')[0].strip() + ', India'
        if name and date and api.plausible_date(date) and loc:
            deadline = api.start_date(api.text(cells[3]))
            yield dict(url=url, name=name, date=date.isoformat(), location=loc,
                       listed_deadline=deadline.isoformat() if deadline else "")


def official_link(raw, api):
    root = api.parse_html(raw)
    for row in root.xpath('//tr[td]'):
        cells = row.xpath('./td')
        if len(cells) < 2 or api.normalized(api.text(cells[0])) not in ('conference web page', 'conference website'):
            continue
        for a in cells[1].xpath('.//a[@href]'):
            u = api.valid_url(a.get('href'))
            if u and not api.same_institution(u, URL):
                return u
    return ""


def collect(state, cfg, api, checkpoint):
    today = api.TODAY
    now = dt.datetime.now(api.INDIA_TZ)
    queue = state.setdefault('cfp_queue', {})
    cached = state.setdefault('source_cache', {})
    # Remove expired candidates, never delete the existing public snapshot.
    for k in list(queue):
        if queue[k].get('date','') < today.isoformat():
            del queue[k]
    stats = dict(listed=0, attempted=0, verified=0, errors=0, cached=0)
    if not cfg.get('cfp_enabled', True):
        return stats
    try:
        raw, final = api.fetch(URL, cfg)
        if api.hostname(final) != 'easychair.org':
            raise ValueError("Unexpected CFP directory redirect")
        discovered = list(listing(raw, api))
        if not api.parse_html(raw).xpath('//table[contains(@class,"ct_table")]'):
            raise ValueError("CFP directory structure not recognized")
        for item in discovered:
            k = item['url'] + '|' + item['date']
            queue[k] = {**queue.get(k, {}), **item}
        stats['listed'] = len(discovered)
    except Exception as ex:
        LOG.warning("CFP directory unavailable: %s", ex)
        stats['errors'] += 1
    stats['cached'] = len(queue)
    checkpoint()
    due = [(k,v) for k,v in queue.items() if v.get('next_attempt','') <= now.isoformat()]
    due.sort(key=lambda kv:(bool(kv[1].get('last_attempt')), kv[1].get('next_attempt',''),
                           kv[1].get('listed_deadline','') < today.isoformat(),kv[1]['date'],kv[0]))
    budget = max(0, int(cfg.get('cfp_verify_per_batch', 30)))
    for k, item in due[:budget]:
        stats['attempted'] += 1
        try:
            raw, final = api.fetch(item['url'], cfg)
            if api.hostname(final) != 'easychair.org':
                raise ValueError("Unexpected CFP detail redirect")
            link = official_link(raw, api)
            rows = api.verify_candidate(item['name'], dt.date.fromisoformat(item['date']),
                                        item['location'], '', link, cfg, final) if link else []
            if rows:
                cached['cfp:' + k] = {'rows': rows, 'last_success': today.isoformat()}
                item['failures'] = 0
                item['next_attempt'] = (now + dt.timedelta(days=7)).isoformat()
                stats['verified'] += len(rows)
            else:
                raise ValueError("Original event evidence missing or mismatched")
        except Exception as ex:
            item['failures'] = int(item.get('failures',0)) + 1
            item['next_attempt'] = (now + dt.timedelta(hours=min(168, 12*2**min(item['failures']-1,4)))).isoformat()
            stats['errors'] += 1
            LOG.info("CFP pending verification: %s (%s)", item['name'], ex)
        item['last_attempt'] = now.isoformat()
        if stats['attempted'] % 10 == 0:
            checkpoint()
    checkpoint()
    LOG.info("CFP discovery: %s", stats)
    return stats
