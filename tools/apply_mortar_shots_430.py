#!/usr/bin/env python3
"""Fill three mortar-shot cards from the munitions classifier and the sapper's album (catalog 430).

`pdf198-5-7088d2537c43` (ВЗ-843А), `pdf198-5-8c0a9e369c44` (ВЗ4), `pdf198-5-26d2703b9929` (ВФ2 ИН)
had no characteristics table. Both sources are already in the repository and already cited by the
cards:

* «Классификатор боеприпасов (1) (1).pdf», pages 109 and 116 — the ledger «Наименование / Индекс /
  Элементы конструкции / Материал / Масса, кг / Категория опасности / Метод утилизации»;
* «Альбом сапёра-минёра» (sprotyvg7.com.ua, PDF-стр. 113 и 117) — the same figures for ВЗ-843А and
  ВЗ4, and for ВФ2 (live) which is the parent of ВФ2 ИН.

Every value below is transcribed from the page as printed. Two things are kept as they are in the
source rather than corrected:

* the index of the ВЗ4 mine is printed «3З2» in the classifier and «З2» in the album;
* the ВФ2 ИН card cites the album page 119, but page 119 of the album is ВО11 — the inert round is
  only in the classifier (page 116), so the table is built from the classifier.

The inert mine's filling is «инертное снаряжение» by definition; the classifier prints no explosive
mass for it, so that row is absent.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 430
SQLITE_PIN = (3, 45, 1)

DATA = {
    'pdf198-5-7088d2537c43': ('109', [
        ('Индекс выстрела', '53-ВЗ-843А'),
        ('Мина', '53-З-843А, масса 17,200 кг'),
        ('Снаряжение', 'зажигательные элементы и жёлтый фосфор (Р-4)'),
        ('Взрыватель', 'М-6 (М-5), индекс 53-В-808, масса 0,128 кг'),
        ('Основной метательный заряд', '54-Ж-843, порох НБЛ-34+ДРП-2, масса 0,03 кг'),
        ('Дополнительный метательный заряд', 'ПММ (Ж-843), порох ВТМ, масса 0,51 кг'),
        ('Вид выстрела', '120-мм зажигательный миномётный выстрел с полным переменным зарядом'),
        ('Категория опасности', 'опасный (без взрывателя и разрывного заряда)'),
        ('Метод утилизации', 'одиночный подрыв через разрывной заряд'),
    ], 'Альбом сапёра-минёра (PDF-стр. 113) даёт те же массы: мина 17,200 кг, взрыватель '
       '0,128 кг, основной заряд 0,03 кг, дополнительный 0,51 кг; индекс выстрела в альбоме '
       'не напечатан.'),
    'pdf198-5-8c0a9e369c44': ('109', [
        ('Индекс выстрела', '3ВЗ4'),
        ('Мина', '3З2 (так в классификаторе; в альбоме — З2), масса 16,300 кг'),
        ('Снаряжение', 'зажигательные элементы и жёлтый фосфор (Р-4)'),
        ('Взрыватель', 'Т-1, индекс 53-Т-081, масса 0,232 кг'),
        ('Основной метательный заряд', '54-Ж-843 и З8, порох НБЛ-34+ДРП-2 и НБПл 22-20+ВТМ, '
                                       'масса 0,03 кг'),
        ('Дополнительный метательный заряд', 'ПММ (Ж-843), порох ВТМ, масса 0,51 кг'),
        ('Вышибной заряд', 'ДРП'),
        ('Вид выстрела', '120-мм зажигательный миномётный выстрел повышенной эффективности с '
                         'полным переменным зарядом'),
        ('Категория опасности', 'опасный (без взрывателя и разрывного заряда)'),
        ('Метод утилизации', 'одиночный подрыв через разрывной заряд'),
    ], 'Альбом сапёра-минёра (PDF-стр. 113) даёт те же массы: мина 16,300 кг, взрыватель '
       'Т-1 0,232 кг, основной заряд 0,03 кг, дополнительный 0,51 кг.'),
    'pdf198-5-26d2703b9929': ('116', [
        ('Индекс выстрела', '3ВФ2 ИН'),
        ('Мина', '3Ф2 ИН, масса 239,00 кг'),
        ('Взрыватель', 'М-17 охолощенный, индекс 3В23, масса 0,400 кг'),
        ('Метательный заряд', 'БН56, порох НБЛ-90+ДРП-2+НбПл 240-100, масса 3,700 кг'),
        ('Средство воспламенения', 'КВ-4, индекс 54-В-024, масса 0,069 кг'),
        ('Заряд реактивного двигателя', 'БН54, порох ВИК-2Д, масса 42,00 кг'),
        ('Средство воспламенения реактивного двигателя', 'МЗУ-6'),
        ('Вид выстрела', '240-мм выстрел с фугасной активно-реактивной миной инертного '
                         'снаряжения'),
        ('Категория опасности', 'опасный'),
        ('Метод утилизации', 'отделение головной части и подрыв реактивного двигателя'),
    ], 'В альбоме сапёра-минёра (PDF-стр. 117) напечатан боевой 240-мм выстрел ВФ2: мина '
       'Ф2 (БЧ Ф3) 239,00 кг, взрыватель М-17 0,400 кг, разрывной заряд 46,50 кг, метательный '
       'заряд 3,700 кг, заряд реактивного двигателя 42,00 кг. Инертное исполнение ВФ2 ИН '
       'описано только в классификаторе, поэтому таблица составлена по нему; разрывного '
       'заряда у инертной мины нет.'),
}

NOTE_TAIL = (' Масса разрывного заряда для инертного исполнения в источнике не приведена, '
             'поэтому этой строки нет.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in DATA:
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
        if '## Характеристики' in cards[cid]['body']:
            raise RuntimeError('%s: таблица уже есть' % cid)

    for cid, (page, rows, album) in DATA.items():
        card = cards[cid]
        note = ('Значения — «Классификатор боеприпасов», страница %s; перенесены из таблицы '
                'источника без пересчёта, пустые поля источника не заполнялись.%s\n\n%s'
                % (page, ' %s' % album, 'Указанная в карточке страница альбома (119) '
                 'содержит другой выстрел (ВО11), поэтому таблица составлена по классификатору.'
                 if cid == 'pdf198-5-26d2703b9929' else
                 'Числовые данные сверены с альбомом сапёра-минёра.'))
        if cid == 'pdf198-5-26d2703b9929':
            note += NOTE_TAIL
        card['body'] = insert_before_notes(card['body'],
            ['## Характеристики', table(rows), '## Примечания', note])
        print('%-26s стр. %-4s строк: %d' % (cid, page, len(rows)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(DATA), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
