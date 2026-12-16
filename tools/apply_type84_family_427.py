#!/usr/bin/env python3
"""Give three Type 84 cards the family data with an explicit caveat (catalog 427).

`mine-audit-v25-cn-type-84a/b/c` had no characteristics. The open sources (ru.wikipedia «Type 84
(мина)», en.wikipedia «Type 84 mine», со ссылками на The New York Times 2011 и HRW) describe the
family as a whole and do not split the figures by variant: they only say there are three variants,
differing by fuze type (magnetic, self-extending tilt rod, contact pressure plate).

The user asked to add that data to the three cards instead of leaving them empty, so each card gets
a section whose heading says outright that the numbers are family-level, plus a note: what the
source calls the variants, and that only the magnetic one is described as having an anti-handling
device. The per-variant identity (which letter is which fuze) is not established by the sources and
is not asserted; the one data point that does tie a variant to a name — «Type 84 Model A with
magnetic fuses» in Misrata 2011 — is quoted as the source words it.

Family data (both wikis agree):

* dispatched by the GBL212 122 mm rocket, export version Type 122-15 ATML, from a BM-21 Grad
  (up to 24 rockets);
* six or eight mines per rocket (sources differ), range about 6–7 km;
* a time fuze on the rocket is set before launch, the head bursts and the mines descend on small
  green parachutes;
* cylindrical body with three prongs forming a spike that pierces the ground and arms the mine;
* penetrator uses the Misznay–Schardin effect, up to 110 mm of rolled homogeneous armour;
* self-destruct selectable 4 to 72 hours.

The discrepancy (6 or 8 mines) is kept as the sources print it instead of being averaged.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 427
SQLITE_PIN = (3, 45, 1)
CARDS = ('mine-audit-v25-cn-type-84a', 'mine-audit-v25-cn-type-84b', 'mine-audit-v25-cn-type-84c')
HEADING = '## Семейство Type 84 — данные, не разделённые по исполнениям'

ROWS = [
    ('Тип', 'противотанковая дистанционно разбрасываемая (scatterable) мина'),
    ('Страна', 'Китай'),
    ('Средство доставки', '122-мм ракета GBL212; экспортный вариант — Type 122-15 ATML'),
    ('Носитель', 'БМ-21 «Град», боекомплект до 24 таких ракет'),
    ('Мин в одной ракете', 'шесть или восемь — источники расходятся'),
    ('Дальность полёта ракеты', 'около 6—7 км'),
    ('Выброс мин', 'временной взрыватель ракеты выставляется перед запуском; головная часть '
                   'разрушается над заданной точкой, мины спускаются на малых зелёных парашютах'),
    ('Корпус', 'цилиндрический; три опоры сходятся в заострённый штырь, входящий в грунт'),
    ('Варианты в семействе', 'три, различаются типом взрывателя: магнитный, с выдвижным '
                             'наклонным стержнем, контактный с нажимной пластиной'),
    ('Устройство защиты от обезвреживания', 'по источнику — у варианта с магнитным взрывателем'),
    ('Принцип поражения', 'боевой элемент на эффекте Мизнэя—Шардина'),
    ('Бронепробиваемость', 'до 110 мм по гомогенной броне'),
    ('Самоликвидация', 'выставляется на срок от 4 до 72 часов'),
]

NOTE = ('Сведения — статьи «Type 84» в русской и английской Википедии (со ссылками на The New '
        'York Times от 7 мая 2011 года и отчёты Human Rights Watch). Ни один из этих источников '
        'не разносит числа по исполнениям A, B и C: они говорят только о трёх вариантах по типу '
        'взрывателя. Поэтому таблица относится к семейству целиком и не является паспортом '
        'именно этой модели. В публикациях о Мисрате (Ливия, май 2011 года) фигурируют «мины '
        'Type 84 Model A с магнитными взрывателями» — это единственная связь обозначения с типом '
        'взрывателя в источниках, и она приведена их словами, без переноса на букву карточки. '
        'Расхождение «шесть или восемь мин в ракете» оставлено как в источниках.')

SOURCE_IDS = {
    'mine-audit-v25-cn-type-84a': 'mine-audit-v25-cn-type-84a-source-wiki-type84',
    'mine-audit-v25-cn-type-84b': 'mine-audit-v25-cn-type-84b-source-wiki-type84',
    'mine-audit-v25-cn-type-84c': 'mine-audit-v25-cn-type-84c-source-wiki-type84',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in CARDS:
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if HEADING in card['body']:
            raise RuntimeError('%s: раздел уже добавлен' % cid)
        card['body'] = insert_before_notes(card['body'],
            [HEADING, table(ROWS), '## Примечания', NOTE])
        card['sources'].append({
            'id': SOURCE_IDS[cid],
            'title': 'Википедия: «Type 84 (мина)» (рус.) и «Type 84 mine» (англ.) — семейство '
                     'GBL212 и три варианта по типу взрывателя',
            'url': 'https://ru.wikipedia.org/wiki/Type_84_(мина)',
            'accessedAt': '2026-12-16',
        })
        print('%-30s строк: %d' % (cid, len(ROWS)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': len(CARDS), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
