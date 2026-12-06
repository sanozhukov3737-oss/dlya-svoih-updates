#!/usr/bin/env python3
"""Fill three cards from an archived ORDATA record and a repository book (catalog 375).

The sweep started from the source URLs the cards already carried, so no new attribution is invented.

**M-51 and M-52 — ORDATA Online, archived copies.** Both cards cite ORDATA but had no figures. The
archive keeps two records: `ordid=1736` is headed «FRENCH LANDMINE, AT, NONMETALLIC, MODEL 1951 &
1952» and gives 300 mm, 94 mm, 7,00 kg; `ordid=1737` is headed «MODEL 1952» and gives 300 mm,
115 mm, 9,00 kg with 9,50 kg net explosive weight. The first record states that the models differ
only in size and charge weight, so the 94 mm / 7 kg set is recorded on the M-51 card as the shared
record's figures, and the 115 mm / 9 kg set on the M-52 card. The 1952 record prints a net explosive
weight larger than the mine's own mass; the card keeps it as printed instead of correcting it.

**No. 69 Mk1 — «Иностранные мины 1», page 5.** The book states that the Valmara mines are also
produced in South Africa and Singapore as «No 69 Mk1 и SPM-2», and gives the family's overall weight
(3,2 kg), hexotol charge (420 g), the four spaced rods of the pressure cap and four 15 m tripwires.
Those are family figures, not the individual item's, so every row says so.

Checked and rejected: CAT-UXO, METIS (Fenix Insight) and Military Periscope put all measurements
behind a paywall — CAT-UXO states it outright («Members only. Additional images, measurements…»);
`militaryrussia.ru` no longer accepts connections; FM 3-34.2 appendix B and FM 20-32 appendix G are
country-and-user lists, not characteristic tables, which is why cards citing them stayed empty;
the Type 84 family is documented only at family level (rocket, 6 or 8 mines, 6—7 km, 110 mm of
armour, 4—72 h self-destruct) without splitting A, B and C, so it was not poured into three
per-variant cards; Riegelmine 44 is described in TM 5-223C §68 without a single figure, which
confirms the earlier refusal to reuse the Riegelmine 43 numbers.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 375
SQLITE_PIN = (3, 45, 1)
ORDATA = 'ORDATA Online (архивная копия, maic.jmu.edu)'
FOREIGN1 = '«Иностранные мины 1»'


def note(source, pages, extra=''):
    return ('Значения — %s, %s; перенесены без пересчёта. %s'
            % (source, pages, (extra.strip() + ' ') if extra.strip() else ''))


DATA = {
    'mine-audit-v25-fr-m-51': [
        '## Характеристики', table([
            ('Наименование в источнике', 'французская противотанковая мина, неметаллическая, модель 1951'),
            ('Запись базы и её охват', '«French landmine, AT, nonmetallic, Model 1951 & 1952» — общая '
                                       'запись на две модели'),
            ('Страна происхождения', 'Франция'),
            ('Диаметр / ширина', '300 мм'),
            ('Длина (высота корпуса)', '94 мм'),
            ('Масса мины', '7,00 кг'),
            ('Тип ВВ', 'тротил'),
            ('Масса ВВ', '7,00 кг — так напечатано в графе Net Explosive/Filler Weight'),
            ('Тип действия', 'фугасная, нажимного действия'),
            ('Корпус', 'неметаллический'),
            ('Штатные взрыватели', 'Model 1950 нажимной химический либо Model 1952 нажимной '
                                   'фрикционный'),
            ('Дополнительно', 'предусмотрено место для взрывателя-ловушки'),
            ('Транспортировка', 'источник предписывает «Do not transport!»'),
            ('Обезвреживание', 'подрывом'),
        ]),
        '## Примечания',
        note(ORDATA, 'запись ordid=1736',
             'Запись описывает сразу две модели и прямо говорит, что они различаются только '
             'размером и массой заряда. Поэтому 94 мм и 7,00 кг отнесены к M-51, а набор для '
             'Model 1952 — 115 мм и 9,00 кг — вынесен в соседнюю карточку M-52. '
             'Цвет мин в источнике неизвестен, на корпусах есть заводские маркировки.'),
    ],
    'mine-audit-v25-fr-m-52': [
        '## Характеристики', table([
            ('Наименование в источнике', 'французская противотанковая мина, неметаллическая, модель 1952'),
            ('Страна происхождения', 'Франция'),
            ('Диаметр / ширина', '300 мм'),
            ('Длина (высота корпуса)', '115 мм'),
            ('Масса мины', '9,00 кг'),
            ('Тип ВВ', 'тротил'),
            ('Масса ВВ', '9,50 кг — так напечатано в графе Net Explosive/Filler Weight'),
            ('Тип действия', 'фугасная, нажимного действия'),
            ('Корпус', 'неметаллический'),
            ('Штатные взрыватели', 'Model 1950 нажимной химический либо Model 1952 нажимной '
                                   'фрикционный'),
            ('Дополнительно', 'предусмотрено место для взрывателя-ловушки'),
            ('Транспортировка', 'требуются особые указания по перевозке'),
            ('Обезвреживание', 'подрывом'),
        ]),
        '## Примечания',
        note(ORDATA, 'запись ordid=1737',
             'В этой записи расчётная масса ВВ (9,50 кг) напечатана больше общей массы мины '
             '(9,00 кг). Значение оставлено как в источнике, без исправления и без усреднения. '
             'Родственная запись ordid=1736 описывает обе модели вместе и даёт для них 300 мм, '
             '94 мм и 7,00 кг; эти числа отнесены к M-51.'),
    ],
    'ref-v8-za-no69mk1': [
        '## Характеристики', table([
            ('Отношение к семейству Valmara', 'по книге мины Valmara выпускались также в ЮАР и '
                                              'Сингапуре — как No 69 Mk1 и SPM-2'),
            ('Общий вес (семейство Valmara V-59 / V-69)', '3,2 кг'),
            ('Масса заряда (семейство Valmara V-59 / V-69)', '420 г гексотола'),
            ('Тип', 'осколочная выпрыгивающая мина кругового поражения'),
            ('Взрыватели', 'двойного действия, по оценке книги — достаточно надёжные'),
            ('Нажимной колпак', 'с большой приведённой площадью датчика цели за счёт четырёх '
                                'разнесённых штырей'),
            ('Штыри', 'с отверстиями в верхней части, могут служить креплением для растяжек'),
            ('Растяжки', 'до четырёх, каждая длиной по 15 м'),
        ]),
        '## Примечания',
        note(FOREIGN1, 'с. 5, раздел об итальянских выпрыгивающих минах Valmara',
             'Книга называет No 69 Mk1 южноафриканским производством мины Valmara, но не даёт '
             'отдельных чисел для этого исполнения: масса и заряд в ней приведены на семейство '
             'V-59 / V-69 целиком. Поэтому строки подписаны «семейство», и 3,2 кг с 420 г '
             'гексотола не выдаются за паспорт конкретно южноафриканской мины. Собственные данные '
             'Landmine Monitor и HRW, на которые опирается карточка, чисел не содержат.'),
    ],
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    missing = [cid for cid in DATA if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек: ' + ', '.join(missing))
    already = [cid for cid in DATA if '## Характеристики' in cards[cid]['body']]
    if already:
        raise RuntimeError('таблица уже есть: ' + ', '.join(already))

    for cid, blocks in DATA.items():
        card = cards[cid]
        card['body'] = insert_before_notes(card['body'], blocks)
        print('%-28s %-40s строк: %d' % (cid, card['title'][:40], blocks[1].count('\n') - 1))

    print('обогащено карточек:', len(DATA))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(DATA), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'cards': len(data['cards'])}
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
