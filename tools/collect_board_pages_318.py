#!/usr/bin/env python3
"""Download every initiation-board page from the shop and keep its specification table.

The shop puts a JavaScript challenge in front of each page, so a plain request returns a stub
that sets a cookie and reloads. The value it sets is written into that stub as a constant, so the
cookie can be sent directly and the real page comes back with its table intact.

This script does that once and stores, for every product URL in the shop's sitemap, the title and
the specification table as plain rows. Later passes read the stored file instead of the network,
so what a card was filled from can be inspected and re-checked.

    python tools/collect_board_pages_318.py
"""
import html
import io
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITEMAPS = ROOT / 'build/sitemap'
OUT = ROOT / 'build/board-pages.json'
SHOP = 'https://bezpeka.pro'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
      'Chrome/125.0.0.0 Safari/537.36')
CHALLENGE = re.compile(r'defaultHash\s*=\s*"([0-9a-f]{32,})"')
TABLE_ROW = re.compile(r'<tr[^>]*>(.*?)</tr>', re.S | re.I)
CELL = re.compile(r'<t[dh][^>]*>(.*?)</t[dh]>', re.S | re.I)
TAG = re.compile(r'<[^>]+>')
TITLE = re.compile(r'<h1[^>]*>(.*?)</h1>', re.S | re.I)


def fetch(url, cookie=None):
    command = ['curl', '-s', '--max-time', '60', '-A', UA,
               '-H', 'Accept-Language: uk-UA,uk;q=0.9']
    if cookie:
        command += ['-H', 'Cookie: challenge_passed=' + cookie]
    command.append(url)
    return subprocess.run(command, capture_output=True, text=True,
                          encoding='utf-8', errors='replace').stdout


def clean(fragment):
    text = TAG.sub(' ', fragment)
    return re.sub(r'\s+', ' ', html.unescape(text)).strip()


def tables(page_html):
    rows = []
    for row in TABLE_ROW.findall(page_html):
        cells = [clean(cell) for cell in CELL.findall(row)]
        if len(cells) >= 2 and all(cells):
            rows.append(cells[:2])
    return rows


def sitemap_urls():
    SITEMAPS.mkdir(parents=True, exist_ok=True)
    index = fetch(SHOP + '/sitemap.xml')
    maps = sorted(set(re.findall(r'https://bezpeka\.pro/content/export/[^\s"<)\]]+', index)))
    urls = []
    for number, url in enumerate(maps, start=1):
        path = SITEMAPS / ('map%02d.xml' % number)
        if not path.exists():
            path.write_text(fetch(url), encoding='utf-8')
            time.sleep(0.2)
        urls += re.findall(r'<loc>([^<]+)</loc>', path.read_text(encoding='utf-8'))
    return [url for url in dict.fromkeys(urls) if '/ru/' not in url]


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    urls = sitemap_urls()
    boards = [url for url in urls
              if re.search(r'initsiats|inicats', url)]
    print('ссылок в картах сайта:', len(urls), '| про инициализацию:', len(boards))

    stub = fetch(SHOP + '/')
    found = CHALLENGE.search(stub)
    if not found:
        print('cookie челленджа не найден — страница могла открыться и без него')
    cookie = found.group(1) if found else None

    pages = {}
    for index, url in enumerate(boards, start=1):
        page_html = fetch(url, cookie)
        if CHALLENGE.search(page_html) and not found:
            retry = CHALLENGE.search(page_html)
            cookie = retry.group(1)
            page_html = fetch(url, cookie)
        title = clean(TITLE.search(page_html).group(1)) if TITLE.search(page_html) else ''
        rows = tables(page_html)
        pages[url] = {'title': title, 'rows': rows, 'bytes': len(page_html)}
        print('  %2d/%d %-58s %s, строк %d'
              % (index, len(boards), url.replace(SHOP + '/', '')[:58], title[:34], len(rows)))
        time.sleep(0.3)

    OUT.write_text(json.dumps(pages, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    with_rows = sum(1 for item in pages.values() if item['rows'])
    print()
    print('страниц сохранено:', len(pages), '| с таблицей:', with_rows)
    print('файл:', OUT)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
