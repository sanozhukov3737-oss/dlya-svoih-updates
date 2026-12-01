#!/usr/bin/env python3
"""Report shared image files and caption contradictions in the catalog.

Mechanical checks only:

* shared files — one byte-identical image referenced by more than one card, grouped by
  SHA-256. Using one picture for several cards is a legitimate editorial choice (a
  family photo, a page with two variants), so a group is not an error by itself. The
  layout is reported: one caption reused for every card, or a caption per card.
* caliber contradictions — the card title carries a caliber and the caption carries a
  different one. That is a copy error, not a matter of interpretation.

Image-size tokens such as ``960x720`` are ignored: the second number above
``MAX_CALIBER_PAIR`` is a pixel dimension, not a caliber.

Usage:
    python3 tools/audit_shared_images.py                       # write the JSON report
    python3 tools/audit_shared_images.py --report other.json
"""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'
ASSETS = ROOT / 'app/src/main/assets'
DEFAULT_REPORT = ROOT / 'research/text-quality-272/shared-images.json'
VERIFIED = ROOT / 'research/text-quality-272/shared-images-verified.json'
PAIR = re.compile(r'(\d{2,3})\s*[×xх*]\s*(\d{1,4})')
MM = re.compile(r'(\d{1,3}(?:[.,]\d{1,2})?)\s*-?\s*мм', re.I)
MAX_CALIBER_PAIR = 300
# A caption that names the source page of the picture it shows. Two cards that share one
# file but cite different pages mean at most one of them describes the file correctly.
PAGE_TITLE = re.compile(r'страниц[аы]\s+([^.;]+)', re.I)
PAGE_NUMBER = re.compile(r'(?:с\.|стр\.|страница|page|pdf)\s*(\d{1,4})', re.I)


def citations(caption):
    """Source-page references only: a page title (`страницы ...`) or a page number."""
    found = {'title:' + re.sub(r'\s+', ' ', match.group(1)).strip().lower()
             for match in PAGE_TITLE.finditer(caption)}
    found |= {'page:' + match.group(1) for match in PAGE_NUMBER.finditer(caption)}
    return found


def calibers(text):
    """Numbers that look like a caliber: `20×139`, `105 мм`, `7,62-мм`."""
    spans, found = [], set()
    for match in PAIR.finditer(text):
        spans.append(match.span())
        if int(match.group(2)) > MAX_CALIBER_PAIR:  # 960x720 is a size, not a caliber
            continue
        found.add((match.group(1), str(int(match.group(2)))))
    for match in MM.finditer(text):
        if any(start <= match.start() < end for start, end in spans):
            continue
        value = match.group(1).replace(',', '.')
        if '.' in value:  # 7,62-мм: the caliber is 7.62, the case length comes from the pair
            value = value.split('.')[1]
        found.add((value, None))
    return found


def audit():
    data = json.loads(CATALOG.read_text(encoding='utf-8'))
    digests, groups, contradictions = {}, collections.defaultdict(list), []
    for card in data['cards']:
        title_calibers = calibers(card['title'])
        for image in card['images']:
            path = ASSETS / image['localPath']
            if path not in digests:
                digests[path] = hashlib.sha256(path.read_bytes()).hexdigest()
            groups[digests[path]].append({'cardId': card['id'], 'title': card['title'],
                                          'caption': image['caption'],
                                          'path': image['localPath']})
            caption_calibers = calibers(image['caption'])
            if not title_calibers or not caption_calibers:
                continue
            title_numbers = {number for number, _ in title_calibers}
            caption_numbers = {number for number, _ in caption_calibers}
            # A caption may mention the case length (20×139) or another caliber as a
            # comparison; a contradiction is a caption with no number from the title.
            if title_numbers & caption_numbers:
                continue
            contradictions.append({
                'cardId': card['id'], 'title': card['title'],
                'titleCalibers': sorted(title_numbers),
                'captionCalibers': sorted(caption_numbers),
                'caption': image['caption'], 'path': image['localPath']})
    shared = [rows for rows in groups.values() if len({row['cardId'] for row in rows}) > 1]
    page_mismatches = []
    for rows in shared:
        cited = {row['cardId']: citations(row['caption']) for row in rows}
        cited = {card_id: values for card_id, values in cited.items() if values}
        if len(cited) < 2:
            continue
        # Cards may add extra references (a printed page next to the PDF page), so the
        # group is consistent as long as all of them share at least one citation.
        common = set.intersection(*cited.values())
        if not common:
            page_mismatches.append({
                'path': rows[0]['path'],
                'citations': [{'cardId': card_id, 'cites': sorted(values)}
                              for card_id, values in cited.items()]})
    # Groups already checked against the primary source stay in the report but stop
    # counting as open questions.
    settled = {}
    if VERIFIED.is_file():
        verified = json.loads(VERIFIED.read_text(encoding='utf-8'))
        for row in verified.get('verified', []):
            settled[row['path']] = row['conclusion']
    for row in page_mismatches:
        row['resolution'] = settled.get(row['path'], 'needs-source')
    unresolved = [row for row in page_mismatches
                  if row['resolution'] == 'needs-source']
    return {
        'generatedAt': '2026-12-01',
        'catalogVersion': data['contentVersion'],
        'note': ('Mechanical grouping by file SHA-256. A shared file is not an error by '
                 'itself; one caption reused across cards, or a caption caliber that '
                 'contradicts the card title, are signals that need an editorial decision.'),
        'sharedGroups': len(shared),
        'cardsInvolved': len({row['cardId'] for rows in shared for row in rows}),
        'oneCaptionGroups': sum(1 for rows in shared
                                if len({row['caption'] for row in rows}) == 1),
        'perCardCaptionGroups': sum(1 for rows in shared
                                    if len({row['caption'] for row in rows}) > 1),
        'caliberContradictions': contradictions,
        'pageAttributionMismatches': page_mismatches,
        'pageAttributionUnresolved': len(unresolved),
        'groups': [{'path': rows[0]['path'],
                    'cards': len({row['cardId'] for row in rows}),
                    'captionLayout': ('one-caption' if len({row['caption'] for row in rows}) == 1
                                      else 'per-card'),
                    'members': rows} for rows in shared],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    result = audit()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                           encoding='utf-8')
    summary = {key: result[key] for key in
               ('sharedGroups', 'cardsInvolved', 'oneCaptionGroups', 'perCardCaptionGroups')}
    summary['caliberContradictions'] = len(result['caliberContradictions'])
    summary['pageAttributionMismatches'] = len(result['pageAttributionMismatches'])
    summary['pageAttributionUnresolved'] = result['pageAttributionUnresolved']
    print(json.dumps(summary, ensure_ascii=False))
    for row in result['caliberContradictions']:
        print(f"  {row['cardId']}: title {row['titleCalibers']} != caption "
              f"{row['captionCalibers']}", file=sys.stderr)
    for row in result['pageAttributionMismatches']:
        print(f"  {row['path']}: one file, several cited pages "
              f"({row['resolution']})", file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
