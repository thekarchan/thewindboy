#!/usr/bin/env python3
"""Validate the public archive inputs and ensure the blog feeds stay separate."""
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import sys
import tomllib
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

required = {'slug', 'title', 'original', 'date', 'byline', 'links', 'topics', 'summary', 'caveat'}
optional = {'quickread', 'application', 'body'}
slugs, urls = set(), set()
articles = {}
data = Path('data/readinghub')
public = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def public_url(value):
    url = urlsplit(value)
    assert url.scheme == 'https' and url.hostname and not url.username and not url.password, value
    assert not url.hostname.endswith(('.chatgpt.site', '.local', '.internal')), value
    return url


def check_body(body, slug):
    assert isinstance(body, dict) and body.keys() == {'language', 'rights', 'rights_url', 'blocks'}, slug
    language = body['language']
    assert isinstance(language, str) and re.fullmatch(r'[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})*', language), slug
    assert isinstance(body['rights'], str) and body['rights'].strip(), slug
    public_url(body['rights_url'])

    fields = {'original'}
    primary_language = language.split('-')[0]
    if primary_language != 'zh':
        fields.add('zh')
    if primary_language not in {'zh', 'en'}:
        fields.add('en')
    assert isinstance(body['blocks'], list) and body['blocks'], slug
    for block in body['blocks']:
        assert isinstance(block, dict) and block.keys() == fields, (slug, fields)
        for markdown in block.values():
            assert isinstance(markdown, str) and markdown.strip(), slug
            assert not re.search(r'<[/!?a-zA-Z]|\{\{[<%]', markdown), (slug, 'use Markdown without HTML or shortcodes')


class LinkCollector(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs))

    def has_external(self, url):
        return any(link.get('href') == url and link.get('target') == '_blank'
                   and 'noopener' in link.get('rel', '').split() for link in self.links)

    def has_internal(self, path):
        return any(unquote(urlsplit(link.get('href', '')).path).endswith(path) and not link.get('target')
                   for link in self.links)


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
        for key in item.keys() - {'links', 'topics', 'body'}:
            assert isinstance(item[key], str) and item[key].strip(), (path, key)
            assert not re.search(r'为什么(?:适合|值得)(?:我|你)(?:读)?|Sentinel_[a-f\d]+|chatgpt\.site', item[key], re.I), (path, key)
        links, topics = item['links'], item['topics']
        assert isinstance(links, list) and 1 <= len(links) <= 5, path
        assert isinstance(topics, list) and 1 <= len(topics) <= 5 and all(isinstance(t, str) and t.strip() for t in topics), path
        for i, link in enumerate(links):
            assert link.keys() == {'label', 'url'} and link['label'].strip(), path
            url = public_url(link['url'])
            if not i:
                canonical = url.hostname.removeprefix('www.'), url.path.rstrip('/'), url.query
                assert canonical not in urls, (path, canonical)
                urls.add(canonical)
        if 'body' in item:
            check_body(item['body'], slug)
        if public:
            article_path = f'/reading/{slug}/'
            article_links = LinkCollector(public / article_path.lstrip('/') / 'index.html')
            assert all(article_links.has_external(link['url']) for link in links), article_path
            assert article_links.has_internal('/tags/阅读/'), article_path
            articles[article_path] = (date, links[0]['url'])
if public:
    archive = public / 'reading'
    page_size = tomllib.loads(Path('hugo.toml').read_text())['pagination']['pagerSize']
    page_count = max(1, (len(articles) + page_size - 1) // page_size)
    rendered = []
    for page_number in range(1, page_count + 1):
        path = archive if page_number == 1 else archive / 'page' / str(page_number)
        page_links = LinkCollector(path / 'index.html')
        rows = [urlsplit(link['href']).path for link in page_links.links
                if 'post-link' in link.get('class', '').split() and not link.get('target')]
        assert len(rows) == min(page_size, len(articles) - len(rendered)), path
        for row in rows:
            assert row in articles and page_links.has_external(articles[row][1]), row
        rendered.extend(rows)
    assert len(rendered) == len(articles) and set(rendered) == set(articles), 'missing or duplicate list entries'
    dates = [articles[row][0] for row in rendered]
    assert dates == sorted(dates, reverse=True), 'Glean list dates are out of order'

    tag_archive = public / 'tags' / '阅读'
    assert not list(tag_archive.rglob('*.xml')), 'unexpected 阅读 tag feed'
    tag_pages = [tag_archive / 'index.html', *tag_archive.glob('page/*/index.html')]
    tagged = set()
    for page in tag_pages:
        tag_links = LinkCollector(page)
        tagged.update(unquote(urlsplit(link.get('href', '')).path)
                      for link in tag_links.links if not link.get('target'))
    assert set(articles) <= tagged, 'missing articles in 阅读 tag'
    for feed in list(public.rglob('*.xml')):
        if 'reading' in feed.relative_to(public).parts:
            raise AssertionError(f'unexpected Glean feed: {feed}')
        if feed.name == 'sitemap.xml':
            continue
        raw = feed.read_text(encoding='utf-8')
        if '<rss' in raw:
            root = ET.fromstring(raw)
            assert all('/reading/' not in node.text for node in root.findall('./channel/item/link') if node.text), feed
    for feed in ['rss.xml', 'latest/rss.xml']:
        assert (public / feed).is_file(), f'missing existing RSS feed: {feed}'
print(f'Glean: {len(slugs)} validated articles')
