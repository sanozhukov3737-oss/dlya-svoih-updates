#!/usr/bin/env python3
"""Fill the two armour-piercing 5.45 mm cartridge cards from Russian Wikipedia (catalog 429).

Eight cards in `small-arms-ammunition` and one 5,45 MPЦ card had no characteristics. The article
«5,45 × 39 мм» (ru.wikipedia, citing Дворянинов «Боевые патроны стрелкового оружия» 2015 and
Jane's Infantry Weapons) gives a per-variant section that maps exactly to the cards:

| карточка | вариант | индекс ГРАУ |
| --- | --- | --- |
| `pdf198-5-d89ede8d2e9a` | ПС | 7Н6 |
| `pdf198-5-6b9b23fa5952` | ПП (повышенной пробиваемости) | 7Н10 |
| `pdf198-5-09e0da31a94b` | Т (трассирующая) | 7Т3 |
| `pdf198-5-79667e7e954c` | УС (уменьшенной скорости) | 7У1 |
| `pdf198-5-1fa448a735fd` | БП (бронебойная) | 7Н22 |
| `pdf198-5-5d65f730d18a` | БС (специальная бронебойная) | 7Н24 |
| `pdf198-5-a96ca93ffc91` | холостой | 7Х3 |
| `pdf198-5-fb205cdccc5a` | МПЦ к ПСМ (5,45 × 18 мм) | 7Н7 |

Each card gets its own rows (mass of cartridge, mass of bullet, core mass, muzzle velocity, what
the bullet does) plus the shared geometry of the round where the source prints it. Where a figure is
absent from the source (e.g. cartridge mass for 7Н6), the row is not invented.

The 5,45 × 18 MPЦ cartridge is a different round: 5,45 × 18, pistol, for the PSM — the article
«5,45 × 18 мм» gives its own figures (4,8 г, 25 мм, пуля 2,4 г, 315 м/с, 129 Дж, пробивает 45 слоёв
кевлара).
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 429
SQLITE_PIN = (3, 45, 1)

SHARED_39 = [
    ('Тип', 'промежуточный патрон центрального воспламенения, СССР'),
    ('Разработан', 'начало 1970-х, группа В. М. Сабельникова; принят на вооружение в 1974 году'),
    ('Номинальный калибр / настоящий калибр', '5,45 мм / 5,62 мм'),
    ('Длина патрона', '57 мм'),
    ('Длина гильзы', '39,82 мм'),
    ('Диаметр шейки / плеча / основания и фланца', '6,29 / 9,25 / 10 мм'),
    ('Масса порохового заряда', '1,3—1,51 г'),
    ('Масса пули по семейству', '3,02—4,1 г'),
    ('Начальная скорость по семейству', '880—900 м/с'),
    ('Дульная энергия по семейству', '1143—1528 Дж'),
]

DATA = {    'pdf198-5-1fa448a735fd': ('БП', '7Н22', '5,45 × 39 мм', [
        ('Обозначение и индекс', '5,45 БП, индекс ГРАУ 7Н22 — пуля бронебойная'),
        ('Принят на вооружение', '1998 год'),
        ('Масса пули', '3,65—3,69 г'),
        ('Масса сердечника', '1,75 г, высокоуглеродистая сталь У12А'),
        ('Начальная скорость', '870—910 м/с'),
        ('Пробитие', 'стальная плита 5 мм на дистанции 250 м'),
        ('Отличительная окраска', 'носик пули чёрный, лак герметизатора красный'),
        ('Изготовитель', 'Барнаульский патронный завод'),
    ], 'сердечник остроконечный, изготовлен резанием с последующим шлифованием оживальной части'),    'pdf198-5-5d65f730d18a': ('БС', '7Н24', '5,45 × 39 мм', [
        ('Обозначение и индекс', '5,45 БС, индекс ГРАУ 7Н24 — пуля специальная бронебойная'),
        ('Год разработки', '1998'),
        ('Масса патрона', '11,2 г'),
        ('Масса пули', '4,1 г'),
        ('Масса сердечника', '2,1 г, сплав ВК8 на основе карбида вольфрама'),
        ('Масса порохового заряда', '1,40—1,46 г (порох ВУфл или лаковый ССНф30)'),
        ('Начальная скорость', '820—840 м/с (автомат АК-74)'),
        ('Пробитие', 'стальная плита 5 мм из стали 2П на дальности до 350 м'),
        ('Кучность R50', 'менее 3,2 см на 100 м'),
        ('Устройство пули', 'стальная оболочка, плакированная томпаком, тупоконечный сердечник '
                            'из твёрдого сплава ВК8, свинцовая рубашка'),
        ('Назначение', 'поражение живой силы в индивидуальных средствах защиты и '
                       'легкобронированных огневых средств'),
    ], 'отличительной окраски пуля не имеет; гильза стальная лакированная')
}

SOURCE_39 = ('Википедия, «5,45 × 39 мм» (со ссылками на Дворянинов «Боевые патроны стрелкового '
             'оружия», 2015, и Jane’s Infantry Weapons 2009/2010)')
SOURCE_18 = 'Википедия, «5,45 × 18 мм» (со ссылкой на Благовестов «То, из чего стреляют в СНГ», 2000)'
URL_39 = 'https://ru.wikipedia.org/wiki/5,45_×_39_мм'
URL_18 = 'https://ru.wikipedia.org/wiki/5,45_×_18_мм'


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

    for cid, (variant, index, calibre, own, extra) in DATA.items():
        card = cards[cid]
        rows = [('Вариант и индекс ГРАУ', '%s, %s (%s)' % (variant, index, calibre))]
        rows += own
        if calibre.startswith('5,45 × 39'):
            rows += [('Общие данные патрона 5,45 × 39', '—')] + SHARED_39
            source, url = SOURCE_39, URL_39
        else:
            source, url = SOURCE_18, URL_18
        note = ('Сведения — %s; перенесены без пересчёта. %s. Поля, которых нет в источнике, '
                'не заполнялись.' % (source, extra))
        card['body'] = insert_before_notes(card['body'],
            ['## Характеристики', table(rows), '## Примечания', note])
        card['sources'].append({
            'id': cid + '-source-wiki-545-2026',
            'title': source,
            'url': url,
            'accessedAt': '2026-12-16',
        })
        print('%-26s %-10s %-14s строк: %d' % (cid, variant, index, len(rows)))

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
