#!/usr/bin/env python3
"""Editorial pass over the mine-fuze cards of catalog 332 (catalog 333).

The 332 batch transcribed nineteen Kravchenko sheets. Re-reading the drawings after the batch
turned up four places where the transcription itself is fine but the commentary around it is
wrong or too thin. Nothing is re-typed from the sheet here and no number changes; the rows are
the same, only labels and notes:

* T.Mi.Z.42 — the 332 note said «номера 6 на плакате нет». The number is on the drawing: its
  leader points at the groove in the striker body above the percussion-cap bush. What is missing
  is the legend line. The note is corrected, the numbering gap stays;
* ВЗДР — the 332 sheet row carried the sheet's own wording «Реактивная смесь» as a parameter
  name. Mercury is not a reactive compound, so the row is renamed «Компонент замедлителя» and the
  sheet wording is quoted in the note instead;
* КД №8 — the card title said «КД-8А / КД-8М — учебные исполнения», while the sheet covers №8-А,
  №8-М and the training №8-А. The title and the first tag are aligned with the sheet; the id stays;
* КД №8 — the note listed «материал вкладыш» and «материал мед» as printed without saying what
  they mean. The transcription stays, the reading is added.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 333
SQLITE_PIN = (3, 45, 1)

OLD_TITLE = 'КД-8А / КД-8М — учебные исполнения'
NEW_TITLE = 'КД №8-А / №8-М / №8-А учебный'

REPLACEMENTS = {
    'pdf198-7-a2d443a53704': [
        ('Пункт 6 в легенде листа отсутствует — нумерация переходит с 5 на 7.',
         'Пункт 6 нанесён на чертеже: его указатель стоит на канавке в корпусе ударника над '
         'капсюльной втулкой. Строки для него в легенде нет — нумерация переходит с 5 на 7. '
         'Пропуск сохранён, номера не перенумерованы.'),
    ],
    'pdf198-7-a99eedc045b3': [
        ('| Реактивная смесь на листе | металлическая ртуть, 25 г |',
         '| Компонент замедлителя | металлическая ртуть, 25 г |'),
        ('Строка «Реактивная смесь» повторяет формулировку листа дословно, хотя металлическая '
         'ртуть сама по себе не является реактивной смесью.',
         'На листе этот компонент назван «Реактивная смесь - металлическая ртуть 25 гр.». '
         'Металлическая ртуть реагентом в смеси не является, поэтому строка таблицы названа '
         'компонентом замедлителя, а формулировка листа приведена здесь дословно.'),
    ],
    'pdf198-7-1e67a2145b85': [
        ('Пункты 12 и 13 напечатаны на листе без окончаний — «материал вкладыш» и '
         '«материал мед»; строки оставлены в этой редакции.',
         'Пункты 12 и 13 напечатаны на листе без окончаний: «материал вкладыш» и «материал '
         'мед». По смыслу это материал вкладыша и медь, но строки оставлены в редакции листа — '
         'подпись не дополнена.'),
    ],
}


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError('Expected catalog %d or %d, got %d'
                           % (VERSION - 1, VERSION, data['contentVersion']))
    cards = {card['id']: card for card in data['cards']}
    missing = [card_id for card_id in REPLACEMENTS if card_id not in cards]
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))

    for card_id, pairs in REPLACEMENTS.items():
        card = cards[card_id]
        for old, new in pairs:
            hits = card['body'].count(old)
            if hits != 1:
                raise RuntimeError('%s: ожидалось одно вхождение текста, найдено %d — %r'
                                   % (card_id, hits, old[:60]))
            card['body'] = card['body'].replace(old, new, 1)
        print('%-30s правок в теле: %d' % (card_id, len(pairs)))

    renaming = cards['pdf198-7-1e67a2145b85']
    if renaming['title'] != OLD_TITLE:
        raise RuntimeError('КД-8: неожиданный заголовок %r' % renaming['title'])
    renaming['title'] = NEW_TITLE
    tags = renaming.get('tags') or []
    if tags and tags[0] == OLD_TITLE:
        tags[0] = NEW_TITLE
        renaming['tags'] = tags
    else:
        raise RuntimeError('КД-8: в tags нет прежнего заголовка — %r' % (tags,))
    print('%-30s заголовок: %r → %r' % (renaming['id'], OLD_TITLE, NEW_TITLE))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(REPLACEMENTS) + 1, 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = ('skipped: SQLite %s is newer than the 3.45.1 pin; run '
                              'tools/build_database_wsl.sh' % sqlite3.sqlite_version)
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
