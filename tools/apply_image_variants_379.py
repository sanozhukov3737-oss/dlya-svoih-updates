#!/usr/bin/env python3
"""Remove a false caption claim about duplicate photos and drop one true duplicate (catalog 379).

Two separate findings.

**A caption sentence that is wrong on 27 cards.** Each of them ends with «Это более крупная исходная
версия ранее использованного снимка; совпадение снимка не служит независимой проверкой точной
модификации». On 25 of those cards there is only one image, so the sentence describes something that
does not exist in the card. On the two cards that really hold two images — `eng-blu-43-b-family` and
`eng-mn-123-family` — the claim is factually false as well: the pair differs by 31 and 34 bits of a
64-bit difference hash, and the pictures are visibly different photographs (BLU-43/B is shown lying
one way in a sand-coloured body and standing the other way in a green body), not one frame at two
sizes. The sentence is removed everywhere; on those two cards it is replaced with a plain statement
that the second picture is a different shot from another source.

**One real duplicate.** `eng-pdf-v7-023` carried the same photograph twice: 660 × 517 from «HPD F2 для
школы» and 480 × 376 from «Инж. боеприпасы иностр армий», identical at hamming distance 0. The
smaller copy is dropped and the larger one kept, as the user asked: two pictures are worth keeping
when they show different angles, not when they repeat one frame. The two books print this same frame
under different designations — «HPD F2» and «HPD F1» — so the kept caption says that instead of
choosing silently.

The audit that found this stays in the repository: `tools/audit_image_variants.py` compares the
difference hashes of images inside one card and reports only near-identical frames.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report
from audit_image_variants import distance, dhash, DUPLICATE_DISTANCE

VERSION = 379
SQLITE_PIN = (3, 45, 1)

FALSE_CLAIM = ('Это более крупная исходная версия ранее использованного снимка; совпадение снимка '
               'не служит независимой проверкой точной модификации.')
# карточки, где снимков действительно два: здесь фразу заменяем, а не вычёркиваем
SECOND_SHOT = {
    'eng-blu-43-b-family': ('Второй снимок — другой ракурс и другой экземпляр из другого '
                            'справочника: на первом мина показана песочного цвета лежащей на '
                            'широкой стороне, на втором — зелёной в вертикальном положении со '
                            'взведённым нажимным элементом. Снимки не заменяют друг друга и не '
                            'служат взаимной проверкой модификации.'),
    'eng-mn-123-family': ('Второй снимок — другой ракурс из другого справочника. Он показывает '
                          'сторону и крепёж, которых не видно на первом снимке, поэтому оба '
                          'изображения оставлены.'),
}

DUPLICATE_CARD = 'eng-pdf-v7-023'
DROPPED_IMAGE = 'eng-pdf-v7-023-school4-5ecdc0f44907'
DROPPED_PATH = 'images/school4-5ecdc0f44907.jpg'
KEPT_IMAGE = 'eng-pdf-v7-023-school3-0473beca97d5'
DUPLICATE_NOTE = (' Этот же кадр напечатан в «Инж. боеприпасы иностр армий» на PDF-стр. 187 под '
                  'другой подписью — «HPD F1». Какая подпись относится к показанному исполнению, '
                  'по двум книгам не устанавливается.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    if DUPLICATE_CARD not in cards:
        raise RuntimeError('нет карточки: ' + DUPLICATE_CARD)

    cleared = 0
    for card in data['cards']:
        for image in card.get('images', []):
            caption = image.get('caption', '')
            if FALSE_CLAIM not in caption:
                continue
            replacement = SECOND_SHOT.get(card['id'], '')
            image['caption'] = caption.replace(FALSE_CLAIM, replacement).replace('  ', ' ').strip()
            cleared += 1
    print('подписей исправлено: %d' % cleared)

    card = cards[DUPLICATE_CARD]
    images = card.get('images', [])
    if not any(image['id'] == DROPPED_IMAGE for image in images):
        raise RuntimeError('дубль уже убран')
    kept = next(image for image in images if image['id'] == KEPT_IMAGE)
    dropped = next(image for image in images if image['id'] == DROPPED_IMAGE)
    kept_path = ASSETS / kept['localPath']
    dropped_path = ASSETS / dropped['localPath']
    gap = distance(dhash(kept_path), dhash(dropped_path))
    if gap > DUPLICATE_DISTANCE:
        raise RuntimeError('снимки не совпадают: расстояние %d' % gap)
    card['images'] = [image for image in images if image['id'] != DROPPED_IMAGE]
    for position, image in enumerate(card['images']):
        image['position'] = position
    if card['thumbnailPath'] == dropped.get('thumbnailPath'):
        card['thumbnailPath'] = kept['thumbnailPath']
    if DUPLICATE_NOTE.strip() not in kept['caption']:
        kept['caption'] = kept['caption'].rstrip() + DUPLICATE_NOTE
    print('%s: убран дубль %s (расстояние %d), оставлен %s'
          % (DUPLICATE_CARD, dropped['localPath'], gap, kept['localPath']))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    dropped_path.unlink(missing_ok=True)
    thumb = ASSETS / dropped['thumbnailPath']
    thumb.unlink(missing_ok=True)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'captions': cleared, 'removedImage': dropped['localPath'],
              'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(card.get('images', [])) for card in data['cards']),
              'shortArticlesLeft': len(short)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
