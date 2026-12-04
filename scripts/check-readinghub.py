#!/usr/bin/env python3
"""Validate the public archive inputs and ensure the blog feeds stay separate."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import re
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

required = {'slug', 'title', 'original', 'date', 'byline', 'links', 'topics', 'summary', 'caveat'}
optional = {'quickread', 'application'}
slugs, urls = set(), set()
data = Path('data/readinghub')
public = Path(sys.argv[1]) if len(sys.argv) > 1 else None

for path in sorted(data.glob('*.json')):
    entries = json.loads(path.read_text(encoding='utf-8'))
    assert isinstance(entries, list) and entries, f'{path}: expected nonempty array'
    for item in entries:
        assert required <= item.keys() <= required | optional, f'{path}: unexpected public fields'
        slug = item['slug']
        assert re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) and len(slug) <= 100 and slug not in slugs, (path, slug)
        slugs.add(slug)
        date = datetime.fromisoformat(item['date'])
        assert date.utcoffset() == timedelta(hours=8) and date.date().isoformat() == path.stem, (path, date)
        for key in item.keys() - {'links', 'topics'}:
            assert isinstance(item[key], str) and item[key].strip(), (path, key)
            assert not re.search(r'为什么(?:适合|值得)(?:我|你)(?:读)?|Sentinel_[a-f\d]+|chatgpt\.site', item[key], re.I), (path, key)
        links, topics = item['links'], item['topics']
        assert isinstance(links, list) and 1 <= len(links) <= 5, path
        assert isinstance(topics, list) and 1 <= len(topics) <= 5 and all(isinstance(t, str) and t.strip() for t in topics), path
        for i, link in enumerate(links):
            assert link.keys() == {'label', 'url'} and link['label'].strip(), path
            url = urlsplit(link['url'])
            assert url.scheme == 'https' and url.hostname and not url.username and not url.password, path
            assert not url.hostname.endswith(('.chatgpt.site', '.local', '.internal')), path
            if not i:
                canonical = url.hostname.removeprefix('www.'), url.path.rstrip('/'), url.query
                assert canonical not in urls, (path, canonical)
                urls.add(canonical)
        if public:
            assert (public / 'reading' / slug / 'index.html').is_file(), (path, slug)
if public:
    assert (public / 'reading/index.html').is_file()
    for feed in list(public.rglob('*.xml')):
        if 'reading' in feed.relative_to(public).parts:
            raise AssertionError(f'unexpected Readinghub feed: {feed}')
        if feed.name == 'sitemap.xml':
            continue
        raw = feed.read_text(encoding='utf-8')
        if '<rss' in raw:
            root = ET.fromstring(raw)
            assert all('/reading/' not in node.text for node in root.findall('./channel/item/link') if node.text), feed
    for feed in ['rss.xml', 'latest/rss.xml']:
        assert (public / feed).is_file(), f'missing existing RSS feed: {feed}'
print(f'Readinghub: {len(slugs)} validated articles')
