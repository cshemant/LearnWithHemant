"""Repair only the site's research navigation in static pages (not footer links).

Default: report missing dropdowns. --apply: change only affected non-jobs files.
Does not regenerate directories, conference data or jobs pages.
"""
import argparse
import re
from pathlib import Path

LINK = re.compile(r'<a\s+href=["\']/research/["\']\s*>\s*Research\s*</a>',re.I)
NAV = re.compile(r'<nav\b[^>]*>.*?</nav\s*>',re.I|re.S)
DESKTOP = '''<div class="nav-dropdown research-dropdown">
<a class="nav-dropdown-trigger" href="/research/" aria-haspopup="true">Research <span aria-hidden="true">▾</span></a>
<div class="nav-dropdown-menu" aria-label="Research menu"><div class="nav-dropdown-group">
<a class="nav-dropdown-child" href="/research/"><span>Research Guidance</span></a>
<a class="nav-dropdown-child" href="/research/conferences/"><span>Upcoming Conferences</span></a>
</div></div></div>'''
MOBILE = '''<details class="mobile-menu-tools"><summary>Research <span aria-hidden="true">▾</span></summary>
<div class="mobile-menu-tools-panel"><a class="mobile-sub-link" href="/research/">Research Guidance</a>
<a class="mobile-sub-link" href="/research/conferences/">Upcoming Conferences</a></div></details>'''

def repair(text):
    def update(m):
        nav=m.group()
        opening=nav.split('>',1)[0]
        classes=re.search(r'\bclass=["\']([^"\']*)',opening,re.I)
        cls=set(classes.group(1).split()) if classes else set()
        if 'mobile-menu-links' in cls:
            return LINK.sub(lambda _:MOBILE,nav,count=1) if not re.search(r'<summary[^>]*>\s*Research\b',nav,re.I) else nav
        if cls.intersection({'nav-links','home-v2-links'}) and 'research-dropdown' not in nav:
            return LINK.sub(lambda _:DESKTOP,nav,count=1)
        return nav
    return NAV.sub(update,text)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    count=0
    for p in sorted(args.root.rglob('*.html')):
        parts=p.relative_to(args.root).parts
        if any(x.startswith('.') for x in parts) or parts[0] in {'jobs','scripts','node_modules','functions'}:continue
        if parts[:2]==('research','conferences'):continue # generated from existing correct header
        try:raw=p.read_bytes();old=raw.decode('utf-8')
        except (UnicodeError,OSError):continue
        new=repair(old)
        if new==old:continue
        print(p.relative_to(args.root).as_posix())
        count+=1
        if args.apply:
            # Preserve the dominant line-endings of the original page.
            if '\r\n' in old:new=re.sub(r'(?<!\r)\n','\r\n',new)
            p.write_bytes(new.encode('utf-8'))
    print(f'{count} affected non-jobs page(s). '+('Repaired.' if args.apply else 'Dry run: no files changed.'))
if __name__=='__main__':main()
